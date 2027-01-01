"""
AgriPulse Application Security, RBAC, TOTP 2FA, Upload & Google Identity Helpers.
Pure helper layer shared across FastAPI routes and persistence modules.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import re
import secrets
import struct
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

from PIL import Image

OWNER_EMAIL = "admin@agripulse.ai"

ADMIN_SECTIONS: Tuple[str, ...] = (
    "overview",
    "visitors",
    "users",
    "billing",
    "security",
    "whatsapp",
    "customize",
    "legal",
    "hardware",
)

ADMIN_ROLES = frozenset({"SUPER_ADMIN", "OPERATIONS_ADMIN", "ADMIN"})
OPERATOR_ROLES = frozenset({
    "SUPER_ADMIN",
    "OPERATIONS_ADMIN",
    "ADMIN",
    "RELIABILITY_ENGINEER",
    "FIELD_TECHNICIAN",
    "MAINTENANCE_PLANNER",
})

ALLOWED_IMAGE_MIME = frozenset({"image/jpeg", "image/jpg", "image/png", "image/webp"})
ALLOWED_IMAGE_EXT = frozenset({".jpg", ".jpeg", ".png", ".webp"})
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_SENSITIVE_CUSTOM_CONFIG_KEYS = (
    "whatsappProPassword",
    "whatsappPassword",
    "whatsapp_automation_pass",
    "whatsapp_automation_email",
    "whatsapp_automation_url",
    "adminWhatsappNumber",
    "admin_alert_whatsapp_number",
    "cronSecret",
    "apiSecret",
    "webhookSecret",
)


def is_full_admin(user: Optional[Dict[str, Any]]) -> bool:
    """Returns True when the user holds a full platform administrator role."""
    if not user:
        return False
    role = str(user.get("role") or "").upper()
    return role in ADMIN_ROLES


def is_operator(user: Optional[Dict[str, Any]]) -> bool:
    """Returns True for authenticated staff roles permitted to operate pumps/work-orders."""
    if not user or not user.get("isActive", True):
        return False
    return str(user.get("role") or "").upper() in OPERATOR_ROLES


def normalize_permissions(raw_perms: Any) -> Dict[str, Any]:
    """
    Normalizes either legacy dict permissions (`{canAccessAdmin, adminSections}`)
    or an explicit section list into a validated structure.
    """
    out: Dict[str, Any] = {}
    raw_sections: List[str] = []
    if isinstance(raw_perms, dict):
        out.update(raw_perms)
        if isinstance(raw_perms.get("adminSections"), list):
            raw_sections = [str(s).strip() for s in raw_perms["adminSections"]]
    elif isinstance(raw_perms, list):
        raw_sections = [str(s).strip() for s in raw_perms]

    clean_sections = [s for s in ADMIN_SECTIONS if s in raw_sections]
    out["adminSections"] = clean_sections
    out["canAccessAdmin"] = bool(out.get("canAccessAdmin")) or len(clean_sections) > 0
    return out


def permitted_sections(user: Optional[Dict[str, Any]]) -> List[str]:
    """Returns allowed `/admin` section keys for the given user."""
    if not user or not user.get("isActive", True):
        return []
    if is_full_admin(user):
        return list(ADMIN_SECTIONS)
    perms = normalize_permissions(user.get("permissions"))
    return perms.get("adminSections", [])


def can_access_section(user: Optional[Dict[str, Any]], section: str) -> bool:
    """Checks server-side authorization for a specific `/admin` section."""
    if section not in ADMIN_SECTIONS:
        return False
    return section in permitted_sections(user)


def safe_token_matches(provided: Optional[str], expected: Optional[str]) -> bool:
    """Constant-time token comparison resilient to variable string lengths."""
    if not provided or not expected:
        return False
    a = hashlib.sha256(provided.encode("utf-8")).digest()
    b = hashlib.sha256(expected.encode("utf-8")).digest()
    return hmac.compare_digest(a, b)


def validate_password_strength(password: str) -> Optional[str]:
    """Returns an error string if the password does not meet policy requirements."""
    pw = (password or "").strip()
    if len(pw) < 8:
        return "Password must be at least 8 characters long and include both letters and numbers."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"[0-9]", pw):
        return "Password must contain at least one letter and one number."
    return None


# ------------------------------------------------------------------
# Pure Python RFC 6238 TOTP (2FA)
# ------------------------------------------------------------------
def generate_totp_secret() -> str:
    """Generates a cryptographically random 160-bit Base32 TOTP secret."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_otpauth_uri(secret: str, account_label: str, issuer: str = "AgriPulse Admin") -> str:
    """Formats an otpauth:// provisioning URI compatible with Google Authenticator / Authy."""
    from urllib.parse import quote
    clean_secret = re.sub(r"[^A-Z2-7]", "", str(secret or "").upper())
    return (
        f"otpauth://totp/{quote(issuer)}:{quote(account_label)}"
        f"?secret={clean_secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"
    )


def _hotp(secret: str, counter: int) -> str:
    clean = re.sub(r"[^A-Z2-7]", "", str(secret or "").upper())
    pad = "=" * (-len(clean) % 8)
    key = base64.b32decode(clean + pad, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code_int:06d}"


def current_totp_code(secret: str, step: int = 30) -> str:
    """Returns the current 6-digit TOTP code for verification and test assertions."""
    return _hotp(secret, int(time.time() // step))


def verify_totp_code(secret: str, code: str, window: int = 1, step: int = 30) -> bool:
    """Constant-time RFC 6238 TOTP validation with +-1 step clock skew tolerance."""
    clean_code = str(code or "").strip()
    if not secret or not re.fullmatch(r"\d{6}", clean_code):
        return False
    counter = int(time.time() // step)
    matched = False
    for drift in range(-window, window + 1):
        expected = _hotp(secret, counter + drift)
        if hmac.compare_digest(expected.encode("utf-8"), clean_code.encode("utf-8")):
            matched = True
    return matched


# ------------------------------------------------------------------
# Strict Multipart Image Upload Validation
# ------------------------------------------------------------------
def _matches_magic_bytes(data: bytes) -> bool:
    if len(data) < 12:
        return False
    if data[:3] == b"\xff\xd8\xff":
        return True  # JPEG
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return True  # PNG
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True  # WebP
    return False


def validate_uploaded_image(
    data: bytes,
    content_type: Optional[str],
    filename: Optional[str],
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> None:
    """
    Validates multipart image uploads by size, MIME allowlist, extension,
    SVG/HTML script rejection, magic-byte header, and PIL decoding integrity.
    Raises ValueError with safe messages on validation failure.
    """
    if not data:
        raise ValueError("Uploaded image file is empty.")
    if len(data) > max_bytes:
        raise ValueError(f"Uploaded image exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).")

    ctype = (content_type or "").split(";")[0].strip().lower()
    if "svg" in ctype or "html" in ctype or "xml" in ctype:
        raise ValueError("SVG and markup files are not allowed for field vision uploads.")
    if ctype and ctype not in ALLOWED_IMAGE_MIME:
        raise ValueError("Unsupported image content type. Allowed: JPEG, PNG, WebP.")

    fname = (filename or "").strip().lower()
    if fname:
        if ".." in fname or "/" in fname or "\\" in fname:
            # Strip directory traversal attempts safely by inspecting basename extension only
            fname = os.path.basename(fname)
        _, ext = os.path.splitext(fname)
        if ext and ext not in ALLOWED_IMAGE_EXT:
            raise ValueError("Unsupported file extension. Allowed: .jpg, .jpeg, .png, .webp.")

    head_lower = data[:512].lstrip().lower()
    if head_lower.startswith(b"<svg") or head_lower.startswith(b"<?xml") or b"<script" in head_lower:
        raise ValueError("Embedded markup/SVG payloads are prohibited.")

    if not _matches_magic_bytes(data):
        raise ValueError("Invalid or corrupted image file signature.")

    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ("JPEG", "PNG", "WEBP"):
                raise ValueError("Image format must be JPEG, PNG, or WebP.")
            img.verify()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to decode uploaded image safely.") from exc


# ------------------------------------------------------------------
# Google Sign-In ID Token Verification
# ------------------------------------------------------------------
def resolve_google_client_id() -> str:
    return (
        os.getenv("GOOGLE_CLIENT_ID")
        or os.getenv("VITE_GOOGLE_CLIENT_ID")
        or ""
    ).strip()


def verify_google_id_token(credential: str, audience: Optional[str] = None) -> Dict[str, str]:
    """Verifies a Google Identity Services ID token and extracts verified identity fields."""
    token = str(credential or "").strip()
    if len(token) < 20 or len(token) > 12000:
        raise ValueError("Invalid Google credential token.")

    target_aud = (audience or resolve_google_client_id()).strip()
    if not target_aud:
        raise ValueError("Google Sign-In Client ID is not configured on the server.")

    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    try:
        payload = google_id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            audience=target_aud,
        )
    except Exception as exc:
        raise ValueError("Could not verify Google account token.") from exc

    sub = str(payload.get("sub") or "").strip()
    email = str(payload.get("email") or "").strip().lower()
    email_verified = bool(payload.get("email_verified"))
    if not sub or not email or not email_verified:
        raise ValueError("Google account email must be verified.")

    return {
        "google_sub": sub,
        "email": email,
        "name": str(payload.get("name") or email.split("@")[0])[:150],
        "avatar": str(payload.get("picture") or "")[:500],
    }


def sanitize_customizations_for_public(customizations: Dict[str, Any]) -> Dict[str, Any]:
    """Strips internal operational/notification secrets before returning public site config."""
    out = dict(customizations or {})
    # Never expose support/webhook operational config publicly except safe support display email
    custom_cfg = dict(out.get("customConfig") or {})
    for secret_key in _SENSITIVE_CUSTOM_CONFIG_KEYS:
        custom_cfg.pop(secret_key, None)

    wa_cfg = custom_cfg.get("whatsappConfig")
    if isinstance(wa_cfg, dict):
        custom_cfg["whatsappConfig"] = {
            "enabled": bool(wa_cfg.get("enabled")),
            "hasCredentials": bool(wa_cfg.get("url") and wa_cfg.get("email")),
            "autoAlertCritical": bool(wa_cfg.get("autoAlertCritical", True)),
            "autoAlertSecurity": bool(wa_cfg.get("autoAlertSecurity", True)),
        }

    out["customConfig"] = custom_cfg
    out["googleAuthEnabled"] = bool(resolve_google_client_id())
    out["googleClientId"] = resolve_google_client_id() or None
    return out
