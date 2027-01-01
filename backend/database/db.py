"""
AgriPulse Neon PostgreSQL Database Persistence Layer.
Connects FastAPI Unified Gateway to Neon Serverless PostgreSQL (`neondb`)
using psycopg 3 with idempotent schema initialization, zero fake operational data,
real RBAC authentication, billing, site customizations, and visitor/cookie analytics.
"""

import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from dotenv import load_dotenv
from psycopg import sql
from psycopg.rows import dict_row

from backend.security import (
    OWNER_EMAIL,
    is_full_admin,
    normalize_permissions,
    sanitize_customizations_for_public,
)

logger = logging.getLogger("agripulse.db")

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parents[1]
load_dotenv(ROOT_DIR / ".env", override=False)
SCHEMA_PATH = BASE_DIR / "schema.sql"
SEED_PATH = BASE_DIR / "seed_data.sql"

_INMEMORY_RATE_LIMITS: Dict[str, Dict[str, Any]] = {}


def get_database_url() -> Optional[str]:
    url = os.getenv("DATABASE_URL")
    return url.strip() if url and url.strip() else None


def hash_password(plain_password: str, iterations: int = 200_000) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    if not stored_hash or not plain_password:
        return False
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, iter_str, salt, hex_hash = stored_hash.split("$", 3)
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                plain_password.encode("utf-8"),
                salt.encode("utf-8"),
                int(iter_str),
            )
            return hmac.compare_digest(dk.hex(), hex_hash)
        except Exception:
            return False
    if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            import bcrypt
            return bcrypt.checkpw(plain_password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            return False
    return False


def classify_referrer(referrer_raw: Optional[str], utm_source: Optional[str] = None) -> str:
    """Classifies traffic origin (Google Search, Facebook, Instagram, Direct Link, etc.)."""
    src = (utm_source or "").strip().lower()
    ref = (referrer_raw or "").strip().lower()
    combined = f"{src} {ref}".strip()

    if not combined:
        return "Direct Link"
    if any(k in combined for k in ("google.", "utm_source=google", "gclid", "googleapis")):
        return "Google Search"
    if any(k in combined for k in ("facebook.", "fb.com", "fbclid", "m.facebook", "l.facebook")):
        return "Facebook"
    if any(k in combined for k in ("instagram.", "l.instagram")):
        return "Instagram"
    if any(k in combined for k in ("youtube.", "youtu.be")):
        return "YouTube"
    if any(k in combined for k in ("linkedin.", "lnkd.in")):
        return "LinkedIn"
    if any(k in combined for k in ("twitter.", "x.com", "t.co")):
        return "Twitter / X"
    if "tiktok." in combined:
        return "TikTok"
    if any(k in combined for k in ("bing.", "yahoo.", "duckduckgo.")):
        return "Search Engine"
    if any(k in combined for k in ("whatsapp", "telegram", "t.me", "wa.me")):
        return "Messaging Link"
    if "github." in combined:
        return "GitHub"
    if ref:
        try:
            host = urlparse(referrer_raw).netloc.lower()
            if host:
                return f"Referral ({host})"
        except Exception:
            pass
    return f"UTM ({utm_source})" if utm_source else "Direct Link"


def parse_user_agent(ua: Optional[str]) -> Dict[str, str]:
    s = (ua or "").lower()
    device = "Mobile" if any(k in s for k in ("mobile", "android", "iphone", "ipad")) else "Desktop"
    if "edg/" in s:
        browser = "Edge"
    elif "chrome/" in s and "edg" not in s:
        browser = "Chrome"
    elif "firefox/" in s:
        browser = "Firefox"
    elif "safari/" in s and "chrome" not in s:
        browser = "Safari"
    else:
        browser = "Other"

    if "windows" in s:
        os_name = "Windows"
    elif "android" in s:
        os_name = "Android"
    elif "iphone" in s or "ipad" in s or "ios" in s:
        os_name = "iOS"
    elif "mac os" in s or "macintosh" in s:
        os_name = "macOS"
    elif "linux" in s:
        os_name = "Linux"
    else:
        os_name = "Unknown"
    return {"device_type": device, "browser": browser, "os": os_name}


class NeonDatabase:
    """Synchronous psycopg3 repository helper with full persistence and admin analytics."""

    def __init__(self, dsn: Optional[str] = None):
        self._explicit_dsn = dsn

    @property
    def dsn(self) -> Optional[str]:
        return self._explicit_dsn or get_database_url()

    @property
    def is_configured(self) -> bool:
        return bool(self.dsn)

    def connect(self):
        if not self.dsn:
            raise RuntimeError("DATABASE_URL is not configured.")
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=12)

    def ping(self) -> bool:
        if not self.is_configured:
            return False
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
            return True
        except Exception as e:
            logger.warning(f"Neon DB ping failed: {e}")
            return False

    def init_schema_and_seed(self) -> Dict[str, Any]:
        """Executes schema.sql and clean seed_data.sql idempotently on Neon PostgreSQL."""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        seed_sql = SEED_PATH.read_text(encoding="utf-8")
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
                cur.execute(seed_sql)
            conn.commit()
        return self.sync_initial_operational_data()

    def ensure_schema_bootstrapped(self) -> None:
        """Idempotent startup check ensuring both core and security/watchdog schemas exist."""
        if not self.is_configured:
            return
        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        to_regclass('public.visitor_sessions') IS NOT NULL AS has_visitors,
                        to_regclass('public.site_customizations') IS NOT NULL AS has_custom,
                        to_regclass('public.esp32_devices') IS NOT NULL AS has_esp32,
                        to_regclass('public.system_alerts') IS NOT NULL AS has_sys_alerts,
                        to_regclass('public.data_breach_reports') IS NOT NULL AS has_breaches,
                        to_regclass('public.security_rate_limits') IS NOT NULL AS has_rate_limits;
                    """
                )
                row = cur.fetchone()
            if not (row and row["has_visitors"] and row["has_custom"] and row["has_esp32"]):
                logger.info("Bootstrapping Neon PostgreSQL schema & clean defaults...")
                self.init_schema_and_seed()
            # Always apply idempotent Section 19 security & watchdog migrations
            self.ensure_security_tables()
        except Exception as e:
            logger.warning(f"Auto-bootstrap check failed: {e}")

    def ensure_security_tables(self) -> None:
        """Idempotent self-healing creation of security, 2FA, DSAR, and watchdog tables."""
        if not self.is_configured:
            return
        sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
        marker = "-- 19. PRODUCTION SECURITY"
        idx = sql_text.find(marker)
        if idx < 0:
            return
        ddl = sql_text[idx:]
        stmts = [
            s.strip()
            for s in ddl.split(";")
            if s.strip() and not all(ln.strip().startswith("--") or not ln.strip() for ln in s.splitlines())
        ]
        with self.connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                for stmt in stmts:
                    cur.execute(stmt + ";")

    def is_visitor_session_consented(self, session_id: str) -> bool:
        if not self.is_configured or not session_id:
            return False
        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT cookie_consent FROM visitor_sessions WHERE id::text = %s LIMIT 1;",
                    (str(session_id),),
                )
                row = cur.fetchone()
            return bool(row and str(row.get("cookie_consent") or "").lower() == "accepted")
        except Exception:
            return False

    def sync_initial_operational_data(self) -> Dict[str, Any]:
        """Syncs only engineering RAG FMEA manuals — injects ZERO fake telemetry or fake pumps."""
        fmea_dir = BASE_DIR.parent.parent / "rag" / "kb" / "fmea"
        counts: Dict[str, int] = {}
        with self.connect() as conn:
            with conn.cursor() as cur:
                if fmea_dir.is_dir():
                    for md in sorted(fmea_dir.glob("*.md")):
                        slug = md.stem
                        content = md.read_text(encoding="utf-8")
                        title = next((ln.lstrip("# ").strip() for ln in content.splitlines() if ln.startswith("#")), slug)
                        cur.execute(
                            """
                            INSERT INTO rag_documents (title, slug, category, content_markdown, total_chunks, is_indexed)
                            VALUES (%s, %s, 'FMEA_STANDARD', %s, %s, TRUE)
                            ON CONFLICT (slug) DO UPDATE SET
                                title = EXCLUDED.title,
                                content_markdown = EXCLUDED.content_markdown,
                                updated_at = NOW();
                            """,
                            (title[:250], slug, content, max(1, len(content) // 700)),
                        )

                for tbl in [
                    "users",
                    "pumps",
                    "irrigation_sectors",
                    "sensor_telemetry",
                    "telemetry_alerts",
                    "work_orders",
                    "rag_documents",
                    "field_crop_scans",
                    "visitor_sessions",
                ]:
                    cur.execute(sql.SQL("SELECT COUNT(*) AS cnt FROM {};").format(sql.Identifier(tbl)))
                    counts[tbl] = cur.fetchone()["cnt"]
            conn.commit()
        return counts

    # ------------------------------------------------------------------
    # Authentication & User Account Persistence
    # ------------------------------------------------------------------
    def _format_user_row(self, r: Dict[str, Any]) -> Dict[str, Any]:
        role_name = r.get("role_name") or "RELIABILITY_ENGINEER"
        perms = normalize_permissions(r.get("permissions_json") or {})
        if role_name in ("SUPER_ADMIN", "OPERATIONS_ADMIN", "ADMIN"):
            perms = {
                **perms,
                "canAccessAdmin": True,
                "adminSections": ["overview", "visitors", "users", "billing", "security", "whatsapp", "customize", "legal", "hardware"],
            }
        return {
            "id": str(r["id"]),
            "email": r["email"],
            "displayName": r["full_name"],
            "name": r["full_name"],
            "role": role_name,
            "roleId": r.get("role_id"),
            "isActive": bool(r.get("is_active", True)),
            "isVerified": bool(r.get("is_verified", True)),
            "isOwner": r["email"].strip().lower() == OWNER_EMAIL,
            "tokenVersion": int(r.get("token_version") or 1),
            "totpEnabled": bool(r.get("two_factor_enabled", False)),
            "authProvider": r.get("auth_provider") or "local",
            "avatarUrl": r.get("avatar_url") or "",
            "phone": r.get("phone_number") or "",
            "consentAnalytics": bool(r.get("consent_analytics", False)),
            "consentMarketing": bool(r.get("consent_marketing", False)),
            "consentAiTraining": bool(r.get("consent_ai_training", False)),
            "birthConfirmed": bool(r.get("birth_confirmed", True)),
            "planTier": r.get("plan_tier") or "FREE",
            "billingStatus": r.get("billing_status") or "ACTIVE",
            "monthlyPriceUsd": float(r.get("monthly_price_usd") or 0.0),
            "nextBillingDate": r["next_billing_date"].isoformat() if r.get("next_billing_date") else None,
            "permissions": perms,
            "settings": r.get("user_settings_json") or {},
            "notes": r.get("notes") or "",
            "organizationId": r.get("assigned_sector_id") or "sector-delta-7",
            "lastLoginAt": r["last_login_at"].isoformat() if r.get("last_login_at") else None,
            "createdAt": r["created_at"].isoformat() if r.get("created_at") else None,
        }

    def authenticate_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        clean_email = (email or "").strip().lower()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.*, r.name AS role_name, up.assigned_sector_id, up.phone_number
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                LEFT JOIN user_profiles up ON up.user_id = u.id
                WHERE LOWER(u.email) = %s;
                """,
                (clean_email,),
            )
            row = cur.fetchone()
            if not row:
                return None
            if not verify_password(password, row["password_hash"]):
                return None
            if not row.get("is_active", True):
                raise PermissionError("Account is suspended by administrator.")
            cur.execute("UPDATE users SET last_login_at = NOW(), updated_at = NOW() WHERE id = %s;", (row["id"],))
            conn.commit()
        return self._format_user_row(row)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.*, r.name AS role_name, up.assigned_sector_id, up.phone_number
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                LEFT JOIN user_profiles up ON up.user_id = u.id
                WHERE u.id::text = %s;
                """,
                (str(user_id),),
            )
            row = cur.fetchone()
        return self._format_user_row(row) if row else None

    def register_user(
        self,
        name: str,
        email: str,
        password: str,
        role_name: str = "RELIABILITY_ENGINEER",
        plan_tier: str = "FREE",
        billing_status: str = "ACTIVE",
        monthly_price_usd: float = 0.0,
        permissions: Optional[Dict[str, Any]] = None,
        user_settings: Optional[Dict[str, Any]] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_email = (email or "").strip().lower()
        pw_hash = hash_password(password)
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE name = %s;", (role_name,))
            role_row = cur.fetchone()
            role_id = role_row["id"] if role_row else 3

            cur.execute("SELECT 1 FROM users WHERE LOWER(email) = %s;", (clean_email,))
            if cur.fetchone():
                raise ValueError("Email address is already registered.")

            uid = str(uuid4())
            perms_json = json.dumps(
                permissions
                or {
                    "canControlPumps": role_name in ("SUPER_ADMIN", "OPERATIONS_ADMIN", "RELIABILITY_ENGINEER"),
                    "canExportData": True,
                    "canUseRAG": True,
                    "canUseVision": True,
                    "canEditThresholds": role_name in ("SUPER_ADMIN", "OPERATIONS_ADMIN"),
                    "canAccessAdmin": role_name in ("SUPER_ADMIN", "OPERATIONS_ADMIN"),
                    "maxPumps": 999 if role_name in ("SUPER_ADMIN", "OPERATIONS_ADMIN") else 20,
                }
            )
            settings_json = json.dumps(
                user_settings
                or {"language": "en", "notifications": True, "theme": "living_intelligence", "refreshIntervalMs": 5000}
            )
            cur.execute(
                """
                INSERT INTO users (
                    id, email, password_hash, full_name, role_id, is_active, is_verified,
                    plan_tier, billing_status, monthly_price_usd, permissions_json, user_settings_json, notes
                ) VALUES (%s, %s, %s, %s, %s, TRUE, TRUE, %s, %s, %s, %s::jsonb, %s::jsonb, %s)
                RETURNING id;
                """,
                (
                    uid,
                    clean_email,
                    pw_hash,
                    name.strip(),
                    role_id,
                    plan_tier,
                    billing_status,
                    float(monthly_price_usd),
                    perms_json,
                    settings_json,
                    notes,
                ),
            )
            cur.execute(
                """
                INSERT INTO user_profiles (user_id, job_title, assigned_sector_id)
                VALUES (%s, %s, 'sector-delta-7')
                ON CONFLICT (user_id) DO NOTHING;
                """,
                (uid, role_name.replace("_", " ").title()),
            )
            cur.execute(
                "INSERT INTO user_notification_preferences (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING;",
                (uid,),
            )
            conn.commit()
        return self.get_user_by_id(uid)  # type: ignore

    def update_user_profile(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            if updates.get("displayName") or updates.get("name"):
                cur.execute(
                    "UPDATE users SET full_name = %s, updated_at = NOW() WHERE id = %s;",
                    ((updates.get("displayName") or updates.get("name"))[:150], user_id),
                )
            if "phone" in updates and updates["phone"] is not None:
                cur.execute(
                    """
                    INSERT INTO user_profiles (user_id, phone_number)
                    VALUES (%s, %s)
                    ON CONFLICT (user_id) DO UPDATE SET phone_number = EXCLUDED.phone_number, updated_at = NOW();
                    """,
                    (user_id, str(updates["phone"])[:30]),
                )
            if "consentAnalytics" in updates:
                cur.execute("UPDATE users SET consent_analytics = %s, updated_at = NOW() WHERE id = %s;", (bool(updates["consentAnalytics"]), user_id))
            if "consentMarketing" in updates:
                cur.execute("UPDATE users SET consent_marketing = %s, updated_at = NOW() WHERE id = %s;", (bool(updates["consentMarketing"]), user_id))
            if "consentAiTraining" in updates:
                cur.execute("UPDATE users SET consent_ai_training = %s, updated_at = NOW() WHERE id = %s;", (bool(updates["consentAiTraining"]), user_id))
            if "birthConfirmed" in updates:
                cur.execute(
                    "UPDATE users SET birth_confirmed = %s, age_confirmed_at = CASE WHEN %s THEN COALESCE(age_confirmed_at, NOW()) ELSE NULL END, updated_at = NOW() WHERE id = %s;",
                    (bool(updates["birthConfirmed"]), bool(updates["birthConfirmed"]), user_id),
                )
            if isinstance(updates.get("settings"), dict):
                cur.execute(
                    "UPDATE users SET user_settings_json = COALESCE(user_settings_json, '{}'::jsonb) || %s::jsonb, updated_at = NOW() WHERE id = %s;",
                    (json.dumps(updates["settings"]), user_id),
                )
            conn.commit()
        return self.get_user_by_id(user_id)

    def authenticate_or_create_google_user(
        self,
        google_sub: str,
        email: str,
        full_name: str,
        avatar_url: str = "",
    ) -> Dict[str, Any]:
        """Authenticates or provisions a Google OAuth user in Neon PostgreSQL."""
        clean_email = (email or "").strip().lower()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.*, r.name AS role_name
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                WHERE u.google_sub = %s OR LOWER(u.email) = %s
                LIMIT 1;
                """,
                (google_sub, clean_email),
            )
            existing = cur.fetchone()
            if existing:
                if not existing.get("is_active", True):
                    raise PermissionError("Account is suspended by administrator.")
                cur.execute(
                    """
                    UPDATE users
                    SET google_sub = COALESCE(google_sub, %s),
                        avatar_url = CASE WHEN COALESCE(%s, '') <> '' THEN %s ELSE avatar_url END,
                        is_verified = TRUE,
                        auth_provider = CASE WHEN auth_provider = 'local' THEN 'local+google' ELSE 'google' END,
                        last_login_at = NOW(),
                        updated_at = NOW()
                    WHERE id = %s;
                    """,
                    (google_sub, avatar_url, avatar_url[:500], existing["id"]),
                )
                conn.commit()
                return self.get_user_by_id(str(existing["id"]))  # type: ignore

            cur.execute("SELECT id FROM roles WHERE name = 'RELIABILITY_ENGINEER' LIMIT 1;")
            role_row = cur.fetchone()
            role_id = role_row["id"] if role_row else 3
            uid = str(uuid4())
            # Unusable random hash for OAuth-created accounts until password explicitly set
            unusable_hash = hash_password(secrets.token_urlsafe(32))
            perms_json = json.dumps({
                "canControlPumps": True,
                "canExportData": True,
                "canUseRAG": True,
                "canUseVision": True,
                "canEditThresholds": False,
                "canAccessAdmin": False,
                "adminSections": [],
                "maxPumps": 20,
            })
            cur.execute(
                """
                INSERT INTO users (
                    id, email, password_hash, full_name, role_id, is_active, is_verified,
                    google_sub, auth_provider, avatar_url, permissions_json, plan_tier, billing_status, last_login_at
                ) VALUES (%s, %s, %s, %s, %s, TRUE, TRUE, %s, 'google', %s, %s::jsonb, 'FREE', 'ACTIVE', NOW());
                """,
                (uid, clean_email, unusable_hash, full_name[:150], role_id, google_sub, avatar_url[:500], perms_json),
            )
            cur.execute(
                """
                INSERT INTO user_profiles (user_id, job_title, assigned_sector_id)
                VALUES (%s, 'Reliability Engineer', 'sector-delta-7')
                ON CONFLICT (user_id) DO NOTHING;
                """,
                (uid,),
            )
            cur.execute(
                "INSERT INTO user_notification_preferences (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING;",
                (uid,),
            )
            conn.commit()
        return self.get_user_by_id(uid)  # type: ignore

    def increment_token_version(self, user_id: str) -> int:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET token_version = COALESCE(token_version, 1) + 1, updated_at = NOW() WHERE id = %s RETURNING token_version;",
                (user_id,),
            )
            row = cur.fetchone()
            conn.commit()
        return int(row["token_version"]) if row else 1

    def get_user_totp_row(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, full_name, two_factor_enabled, two_factor_secret, two_factor_pending_secret FROM users WHERE id::text = %s;",
                (str(user_id),),
            )
            return cur.fetchone()

    def set_totp_pending_secret(self, user_id: str, secret: str) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET two_factor_pending_secret = %s, updated_at = NOW() WHERE id = %s;",
                (secret, user_id),
            )
            conn.commit()

    def confirm_user_totp(self, user_id: str, secret: str) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET two_factor_enabled = TRUE,
                    two_factor_secret = %s,
                    two_factor_pending_secret = NULL,
                    updated_at = NOW()
                WHERE id = %s;
                """,
                (secret, user_id),
            )
            conn.commit()

    def disable_user_totp(self, user_id: str) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET two_factor_enabled = FALSE,
                    two_factor_secret = NULL,
                    two_factor_pending_secret = NULL,
                    updated_at = NOW()
                WHERE id = %s;
                """,
                (user_id,),
            )
            conn.commit()

    def create_password_reset_token(self, email: str, ttl_minutes: int = 20) -> Optional[Dict[str, str]]:
        clean_email = (email or "").strip().lower()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id, email, is_active FROM users WHERE LOWER(email) = %s;", (clean_email,))
            u = cur.fetchone()
            if not u or not u.get("is_active", True):
                return None
            raw_token = secrets.token_urlsafe(32)
            tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
            cur.execute(
                "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s);",
                (u["id"], tok_hash, expires_at),
            )
            conn.commit()
        return {"userId": str(u["id"]), "email": u["email"], "rawToken": raw_token, "expiresAt": expires_at.isoformat()}

    def consume_password_reset_token(self, raw_token: str, new_password: str) -> Optional[str]:
        tok_hash = hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()
        pw_hash = hash_password(new_password)
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, expires_at, used_at
                FROM password_reset_tokens
                WHERE token_hash = %s
                LIMIT 1;
                """,
                (tok_hash,),
            )
            row = cur.fetchone()
            if not row or row.get("used_at") is not None:
                return None
            if row["expires_at"] < datetime.now(timezone.utc):
                return None
            cur.execute("UPDATE password_reset_tokens SET used_at = NOW() WHERE id = %s;", (row["id"],))
            cur.execute(
                """
                UPDATE users
                SET password_hash = %s,
                    token_version = COALESCE(token_version, 1) + 1,
                    updated_at = NOW()
                WHERE id = %s;
                """,
                (pw_hash, row["user_id"]),
            )
            conn.commit()
            return str(row["user_id"])

    def check_and_bump_rate_limit(
        self,
        rate_key: str,
        max_hits: int = 10,
        window_seconds: int = 900,
        block_seconds: int = 900,
    ) -> Dict[str, Any]:
        """DB-backed rate limiter with automatic in-memory fallback."""
        now = datetime.now(timezone.utc)
        if not self.is_configured:
            entry = _INMEMORY_RATE_LIMITS.get(rate_key)
            if entry and entry.get("blocked_until") and entry["blocked_until"] > now:
                return {"allowed": False, "remaining": 0}
            if not entry or (now - entry["window_start"]).total_seconds() > window_seconds:
                _INMEMORY_RATE_LIMITS[rate_key] = {"hits": 1, "window_start": now, "blocked_until": None}
                return {"allowed": True, "remaining": max(0, max_hits - 1)}
            entry["hits"] += 1
            if entry["hits"] > max_hits:
                entry["blocked_until"] = now + timedelta(seconds=block_seconds)
                return {"allowed": False, "remaining": 0}
            return {"allowed": True, "remaining": max(0, max_hits - entry["hits"])}

        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute("SELECT * FROM security_rate_limits WHERE rate_key = %s;", (rate_key[:180],))
                row = cur.fetchone()
                if row and row.get("blocked_until") and row["blocked_until"] > now:
                    return {"allowed": False, "remaining": 0, "blockedUntil": row["blocked_until"].isoformat()}

                reset_window = (
                    row is None
                    or (now - row["window_started_at"]).total_seconds() > window_seconds
                )
                if reset_window:
                    cur.execute(
                        """
                        INSERT INTO security_rate_limits (rate_key, hit_count, window_started_at, blocked_until, updated_at)
                        VALUES (%s, 1, NOW(), NULL, NOW())
                        ON CONFLICT (rate_key) DO UPDATE SET
                            hit_count = 1,
                            window_started_at = NOW(),
                            blocked_until = NULL,
                            updated_at = NOW();
                        """,
                        (rate_key[:180],),
                    )
                    conn.commit()
                    return {"allowed": True, "remaining": max(0, max_hits - 1)}

                next_hits = int(row["hit_count"] or 0) + 1
                if next_hits > max_hits:
                    blocked_until = now + timedelta(seconds=block_seconds)
                    cur.execute(
                        """
                        UPDATE security_rate_limits
                        SET hit_count = %s, blocked_until = %s, updated_at = NOW()
                        WHERE rate_key = %s;
                        """,
                        (next_hits, blocked_until, rate_key[:180]),
                    )
                    conn.commit()
                    return {"allowed": False, "remaining": 0, "blockedUntil": blocked_until.isoformat()}

                cur.execute(
                    "UPDATE security_rate_limits SET hit_count = %s, updated_at = NOW() WHERE rate_key = %s;",
                    (next_hits, rate_key[:180]),
                )
                conn.commit()
                return {"allowed": True, "remaining": max(0, max_hits - next_hits)}
        except Exception as exc:
            logger.debug(f"Rate limit DB check fallback: {exc}")
            return {"allowed": True, "remaining": max_hits}

    # ------------------------------------------------------------------
    # Fleet, Telemetry & Physical Rig Persistence (NO FAKE DEFAULTS)
    # ------------------------------------------------------------------
    def get_sectors(self) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.*, COUNT(p.id) AS pumps_count
                FROM irrigation_sectors s
                LEFT JOIN pumps p ON p.sector_id = s.id
                GROUP BY s.id
                ORDER BY s.id;
                """
            )
            rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "type": r["irrigation_type"],
                "acreage": f"{int(float(r['area_hectares'])):,} Hectares",
                "crops": r["target_crops"],
                "pumpsCount": int(r["pumps_count"] or 0),
                "nominalPressure": float(r["nominal_pressure_bar"] or 0.0),
                "nominalFlow": float(r["nominal_flow_lpm"] or 0.0),
            }
            for r in rows
        ]

    def get_pumps(self, sector_id: Optional[str] = None, status: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        sql = """
            SELECT p.*,
                t.vibration_rms_max, t.bearing_temp_c, t.discharge_pressure_bar,
                t.suction_pressure_bar, t.current_amp, t.flow_rate_lpm,
                t.frequency_hz, t.active_power_kw, t.fft_spectrum_json,
                th.vibration_warning_mm_s, th.vibration_critical_mm_s,
                th.temp_warning_c, th.temp_critical_c
            FROM pumps p
            LEFT JOIN LATERAL (
                SELECT * FROM sensor_telemetry st
                WHERE st.pump_id = p.id
                ORDER BY st.recorded_at DESC
                LIMIT 1
            ) t ON TRUE
            LEFT JOIN system_thresholds th ON th.id = 1
            ORDER BY CASE p.current_status
                WHEN 'CRITICAL' THEN 1
                WHEN 'WARNING' THEN 2
                WHEN 'HEALTHY' THEN 3
                ELSE 4 END, p.id;
        """
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()

        out = []
        for r in rows:
            if sector_id and r["sector_id"] != sector_id:
                continue
            if status and status != "ALL" and r["current_status"] != status:
                continue
            if search:
                s = search.lower()
                if not (s in r["id"].lower() or s in r["name"].lower() or s in r["model"].lower()):
                    continue

            vib = float(r["vibration_rms_max"]) if r.get("vibration_rms_max") is not None else 0.0
            temp = float(r["bearing_temp_c"]) if r.get("bearing_temp_c") is not None else 0.0
            press = float(r["discharge_pressure_bar"]) if r.get("discharge_pressure_bar") is not None else 0.0
            suct = float(r["suction_pressure_bar"]) if r.get("suction_pressure_bar") is not None else 0.0
            curr = float(r["current_amp"]) if r.get("current_amp") is not None else 0.0
            flow = float(r["flow_rate_lpm"]) if r.get("flow_rate_lpm") is not None else 0.0
            freq = float(r["frequency_hz"]) if r.get("frequency_hz") is not None else 0.0
            pwr = float(r["active_power_kw"]) if r.get("active_power_kw") is not None else 0.0
            raw_json = r.get("fft_spectrum_json") or {}

            out.append({
                "id": r["id"],
                "name": r["name"],
                "sectorId": r["sector_id"],
                "model": r["model"],
                "serial": r["serial_number"],
                "status": r["current_status"],
                "healthScore": int(r["current_health_score"] if r.get("current_health_score") is not None else 100),
                "rulHours": int(r["current_rul_hours"] if r.get("current_rul_hours") is not None else 1850),
                "rulWindow": r["current_rul_window"] or "Live telemetry streaming",
                "failureMode": r["current_failure_mode"] or "Nominal Operation",
                "urgency": r["urgency_level"] or "NORMAL",
                "lastSync": r["last_sync_at"].isoformat() if r["last_sync_at"] else "",
                "metrics": {
                    "vibrationRms": round(vib, 3),
                    "couplingVibrationRms": round(float(raw_json.get("sensor_13", 0.0)), 3),
                    "casingTemp": round(temp, 1),
                    "dischargePressure": round(press, 2),
                    "suctionPressure": round(suct, 2),
                    "motorCurrent": round(curr, 2),
                    "flowRate": round(flow, 2),
                    "frequencyHz": round(freq, 1),
                    "powerKw": round(pwr, 3),
                    "soilMoisturePct": raw_json.get("soil_moisture_pct"),
                    "airTempC": raw_json.get("air_temp_c"),
                    "airHumidityPct": raw_json.get("air_humidity_pct"),
                    "isRaining": raw_json.get("is_raining"),
                },
                "thresholds": {
                    "vibrationWarning": float(r["vibration_warning_mm_s"] or 4.5),
                    "vibrationCritical": float(r["vibration_critical_mm_s"] or 7.1),
                    "tempWarning": float(r["temp_warning_c"] or 75.0),
                    "tempCritical": float(r["temp_critical_c"] or 90.0),
                    "pressureMax": 7.5,
                    "currentMax": 30.0,
                },
                "installationDate": str(r["commissioning_date"]),
                "cumulativeRuntimeHours": 0,
                "technicianNotes": r["current_failure_mode"] or "Live physical rig telemetry.",
            })
        return out

    def get_pump_telemetry(self, pump_id: str, limit: int = 36) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT recorded_at, vibration_rms_max, bearing_temp_c, discharge_pressure_bar, current_amp, flow_rate_lpm, fft_spectrum_json
                FROM sensor_telemetry
                WHERE pump_id = %s
                ORDER BY recorded_at DESC
                LIMIT %s;
                """,
                (pump_id, limit),
            )
            rows = list(reversed(cur.fetchall()))
        return [
            {
                "time": r["recorded_at"].strftime("%H:%M:%S") if r["recorded_at"] else "",
                "timestamp": r["recorded_at"].isoformat() if r["recorded_at"] else "",
                "vibration": float(r["vibration_rms_max"]),
                "temp": float(r["bearing_temp_c"]),
                "pressure": float(r["discharge_pressure_bar"]),
                "current": float(r["current_amp"]),
                "flow": float(r["flow_rate_lpm"]),
                "raw": r["fft_spectrum_json"] or {},
            }
            for r in rows
        ]

    def get_recent_sensor_buffer_rows(self, pump_id: str, limit: int = 65) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT recorded_at, vibration_rms_max, bearing_temp_c, discharge_pressure_bar, current_amp, flow_rate_lpm, fft_spectrum_json
                FROM sensor_telemetry
                WHERE pump_id = %s
                ORDER BY recorded_at DESC
                LIMIT %s;
                """,
                (pump_id, limit),
            )
            rows = list(reversed(cur.fetchall()))

        buffer_rows: List[Dict[str, Any]] = []
        for r in rows:
            raw = r.get("fft_spectrum_json") or {}
            buffer_rows.append({
                "pump_id": pump_id,
                "timestamp": r["recorded_at"],
                "sensor_00": float(raw.get("sensor_00", r["vibration_rms_max"])),
                "sensor_04": float(raw.get("sensor_04", 2500.0)),
                "sensor_05": float(raw.get("sensor_05", r["current_amp"])),
                "sensor_11": float(raw.get("sensor_11", r["current_amp"])),
                "sensor_13": float(raw.get("sensor_13", r["vibration_rms_max"])),
                "sensor_28": float(raw.get("sensor_28", r["flow_rate_lpm"])),
                "sensor_40": float(raw.get("sensor_40", r["bearing_temp_c"])),
                "sensor_48": raw.get("sensor_48"),
            })
        return buffer_rows

    def record_telemetry_and_prediction(
        self,
        pump_id: str,
        readings: Dict[str, Any],
        pred: Optional[Dict[str, Any]] = None,
        device_meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        vib = float(readings.get("sensor_00") or 0.0)
        temp = float(readings.get("sensor_40") or 0.0)
        curr = float(readings.get("sensor_05") or 0.0)
        flow = float(readings.get("sensor_28") or 0.0)
        press = float(readings.get("sensor_48") or 0.0)
        is_proto = str(readings.get("mode", "prototype")).lower() == "prototype"
        volts = 12.0 if is_proto else 380.0
        power_kw = round((volts * curr) / 1000.0, 3)

        with self.connect() as conn, conn.cursor() as cur:
            # Ensure base sector exists
            cur.execute(
                """
                INSERT INTO irrigation_sectors (id, name, irrigation_type, area_hectares, target_crops, nominal_pressure_bar, nominal_flow_lpm)
                VALUES ('sector-delta-7', 'Primary Live Rig Sector', 'ESP32 Edge Telemetry Rig', 0.00, 'Live Crop & Pump Rig', 0.00, 0.00)
                ON CONFLICT (id) DO NOTHING;
                """
            )
            cur.execute("SELECT 1 FROM pumps WHERE id = %s;", (pump_id,))
            if not cur.fetchone():
                cur.execute(
                    """
                    INSERT INTO pumps (
                        id, name, sector_id, model, serial_number, rated_power_kw, rated_speed_rpm,
                        rated_flow_lpm, rated_head_meters, commissioning_date, current_status, current_health_score
                    ) VALUES (
                        %s, %s, 'sector-delta-7', %s, %s, %s, %s, %s, %s, CURRENT_DATE, 'HEALTHY', 100
                    ) ON CONFLICT (id) DO NOTHING;
                    """,
                    (
                        pump_id,
                        f"Pump {pump_id} (Live ESP32 Rig)" if is_proto else f"Pump {pump_id}",
                        "AD20P-1230C 12V DC + ESP32" if is_proto else "Centrifugal Irrigation Pump",
                        f"SN-{pump_id}",
                        0.01 if is_proto else 15.0,
                        2500 if is_proto else 2900,
                        4.0 if is_proto else 450.0,
                        3.0 if is_proto else 45.0,
                    ),
                )

            cur.execute(
                """
                INSERT INTO sensor_telemetry (
                    pump_id, recorded_at,
                    vibration_rms_x, vibration_rms_y, vibration_rms_z, vibration_rms_max, vibration_peak_g,
                    bearing_temp_c, motor_casing_temp_c, suction_pressure_bar, discharge_pressure_bar,
                    flow_rate_lpm, current_amp, voltage_volts, active_power_kw, frequency_hz, cavitation_index,
                    fft_spectrum_json
                ) VALUES (
                    %s, NOW(),
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s::jsonb
                );
                """,
                (
                    pump_id,
                    round(vib * 0.9, 3), round(vib * 0.95, 3), round(vib, 3), round(vib, 3), round(vib * 1.4, 3),
                    round(temp, 2), round(temp, 2), 0.0, round(press, 3),
                    round(flow, 3), round(curr, 3), volts, power_kw, 0.0 if is_proto else 50.0, 0.0,
                    json.dumps(readings, default=str),
                ),
            )

            if pred:
                st = pred.get("status", "NORMAL")
                mapped_status = "HEALTHY" if st in ("NORMAL", "INITIALIZING") else st
                health = int(round(float(pred.get("health_index_pct", 100.0))))
                rul = int(pred.get("rul_hours") or 2500)
                summary = pred.get("attribution_summary") or {}
                failure_mode = summary.get("hypothesis_title") or (
                    "Pump Standby (Motor Unpowered — Live Sensors Active)"
                    if st == "STANDBY"
                    else ("Warming up live telemetry buffer" if st == "INITIALIZING" else "Nominal Live Operation")
                )

                cur.execute(
                    """
                    UPDATE pumps
                    SET current_status = %s,
                        current_health_score = %s,
                        current_rul_hours = %s,
                        current_rul_window = %s,
                        current_failure_mode = %s,
                        last_sync_at = NOW(),
                        updated_at = NOW()
                    WHERE id = %s;
                    """,
                    (mapped_status, health, rul, pred.get("rul_window"), failure_mode[:250], pump_id),
                )

                cur.execute(
                    """
                    INSERT INTO weibull_predictions (
                        pump_id, rul_estimated_hours, rul_lower_bound_hours, rul_upper_bound_hours,
                        shape_parameter_beta, scale_parameter_eta, failure_probability_24h, failure_probability_7d,
                        diagnosed_fault, top_shap_features
                    ) VALUES (%s, %s, %s, %s, 2.400, 1850.00, %s, %s, %s, %s::jsonb);
                    """,
                    (
                        pump_id,
                        rul,
                        max(2, int(rul * 0.8)),
                        int(rul * 1.2),
                        round(min(0.99, float(pred.get("smooth_risk_score", 0.0))), 4),
                        round(min(0.99, float(pred.get("smooth_risk_score", 0.0)) * 1.5), 4),
                        failure_mode[:145],
                        json.dumps(pred.get("sensor_contributions_pct") or {}),
                    ),
                )

            if device_meta:
                dev_id = str(device_meta.get("device_id") or f"esp32-{pump_id}")[:80]
                cur.execute(
                    """
                    INSERT INTO esp32_devices (device_id, pump_id, firmware_version, last_rssi, last_ip, packets_received, last_payload_json, last_seen_at)
                    VALUES (%s, %s, %s, %s, %s, 1, %s::jsonb, NOW())
                    ON CONFLICT (device_id) DO UPDATE SET
                        pump_id = EXCLUDED.pump_id,
                        firmware_version = EXCLUDED.firmware_version,
                        last_rssi = EXCLUDED.last_rssi,
                        last_ip = EXCLUDED.last_ip,
                        packets_received = esp32_devices.packets_received + 1,
                        last_payload_json = EXCLUDED.last_payload_json,
                        last_seen_at = NOW();
                    """,
                    (
                        dev_id,
                        pump_id,
                        str(device_meta.get("firmware_version") or "esp32")[:80],
                        device_meta.get("rssi"),
                        str(device_meta.get("ip") or "")[:64],
                        json.dumps(readings, default=str),
                    ),
                )
            conn.commit()

    def get_alerts(self, status_filter: str = "ALL", limit: int = 20) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.*, p.sector_id
                FROM telemetry_alerts a
                LEFT JOIN pumps p ON p.id = a.pump_id
                WHERE a.is_resolved = FALSE
                ORDER BY a.created_at DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = cur.fetchall()

        alerts = []
        for r in rows:
            st = "READ" if r["is_acknowledged"] else "UNREAD"
            if status_filter and status_filter != "ALL" and st != status_filter:
                continue
            alerts.append({
                "id": r["id"],
                "pumpId": r["pump_id"],
                "sectorId": r.get("sector_id") or "sector-delta-7",
                "severity": r["severity"],
                "status": st,
                "timestamp": r["created_at"].isoformat() if r["created_at"] else "",
                "title": r["title"],
                "summary": r["description"],
                "finding": r["description"],
                "prescribedAction": f"Value {float(r['triggered_value']):.2f} {r['unit']} vs limit {float(r['threshold_limit']):.2f} {r['unit']}.",
            })

        unread = sum(1 for a in alerts if a["status"] == "UNREAD")
        return {"alerts": alerts, "total": len(alerts), "unreadCount": unread}

    def create_alert(self, pump_id: str, severity: str, title: str, description: str, value: float, limit: float, unit: str) -> str:
        alert_id = f"ALT-{int(datetime.now(timezone.utc).timestamp()) % 100000}-{secrets.token_hex(2)}"
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO telemetry_alerts (id, pump_id, severity, title, description, triggered_value, threshold_limit, unit)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING;
                """,
                (alert_id, pump_id, severity, title[:200], description, round(value, 2), round(limit, 2), unit[:20]),
            )
            conn.commit()
        return alert_id

    def mark_alert_read(self, alert_id: str) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("UPDATE telemetry_alerts SET is_acknowledged = TRUE, acknowledged_at = NOW() WHERE id = %s;", (alert_id,))
            conn.commit()

    def mark_all_alerts_read(self) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("UPDATE telemetry_alerts SET is_acknowledged = TRUE, acknowledged_at = NOW() WHERE is_acknowledged = FALSE;")
            conn.commit()

    def dismiss_alert(self, alert_id: str) -> None:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("UPDATE telemetry_alerts SET is_resolved = TRUE, resolved_at = NOW() WHERE id = %s;", (alert_id,))
            conn.commit()

    def get_work_orders(self, status_filter: Optional[str] = None, pump_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT w.*, u.full_name AS assignee_name
                FROM work_orders w
                LEFT JOIN users u ON u.id = w.assigned_to
                ORDER BY w.created_at DESC;
                """
            )
            rows = cur.fetchall()
            cur.execute("SELECT work_order_id, step_number, step_title, is_verified FROM loto_checklists ORDER BY step_number;")
            loto_rows = cur.fetchall()

        loto_map: Dict[str, List[str]] = {}
        for l in loto_rows:
            loto_map.setdefault(l["work_order_id"], []).append(l["step_title"])

        status_to_ui = {"OPEN": "SCHEDULED", "IN_PROGRESS": "IN_PROGRESS", "PENDING_PARTS": "BACKLOG", "COMPLETED": "VERIFIED"}
        priority_to_ui = {"EMERGENCY": "P1_CRITICAL", "HIGH": "P2_HIGH", "MEDIUM": "P2_HIGH", "LOW": "P3_ROUTINE"}

        out = []
        for r in rows:
            ui_status = status_to_ui.get(r["status"], r["status"])
            if status_filter and status_filter != "ALL" and ui_status != status_filter and r["status"] != status_filter:
                continue
            if pump_id and r["pump_id"] != pump_id:
                continue
            loto_steps = loto_map.get(r["id"], [])
            out.append({
                "id": r["id"],
                "pumpId": r["pump_id"],
                "title": r["title"],
                "description": r["description"],
                "priority": priority_to_ui.get(r["priority"], r["priority"]),
                "status": ui_status,
                "assignedTechnician": r["assignee_name"] or "Unassigned",
                "estimatedDowntimeHours": float(r["estimated_hours"] or 2.0),
                "targetCompletion": r["due_date"].strftime("%Y-%m-%d %H:%M") if r["due_date"] else "Within 48h",
                "spareParts": [],
                "safetyRequirements": " | ".join(loto_steps[:2]) if loto_steps else "Standard LOTO Protocol",
                "lotoSteps": loto_steps,
                "createdAt": r["created_at"].isoformat() if r["created_at"] else "",
            })
        return out

    def create_work_order(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        wo_id = payload.get("id") or f"WO-{int(datetime.now(timezone.utc).timestamp()) % 100000}"
        ui_prio = payload.get("priority", "P2_HIGH")
        db_prio = {"P1_CRITICAL": "EMERGENCY", "P2_HIGH": "HIGH", "P3_ROUTINE": "LOW"}.get(ui_prio, "HIGH")
        ui_status = payload.get("status", "SCHEDULED")
        db_status = {"SCHEDULED": "OPEN", "IN_PROGRESS": "IN_PROGRESS", "BACKLOG": "PENDING_PARTS", "VERIFIED": "COMPLETED"}.get(ui_status, "OPEN")
        pump_id = payload.get("pumpId", "P-04")
        title = payload.get("title", "Scheduled Maintenance")
        desc = payload.get("description") or payload.get("safetyRequirements") or title
        est_hours = float(payload.get("estimatedDowntimeHours", 2.0))
        loto_steps = payload.get("lotoSteps") or [payload.get("safetyRequirements") or "Isolate power feed and apply LOTO padlock."]

        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pumps WHERE id = %s;", (pump_id,))
            if not cur.fetchone():
                cur.execute(
                    """
                    INSERT INTO irrigation_sectors (id, name, irrigation_type, area_hectares, target_crops, nominal_pressure_bar, nominal_flow_lpm)
                    VALUES ('sector-delta-7', 'Primary Live Rig Sector', 'ESP32 Edge Telemetry Rig', 0.00, 'Live Crop & Pump Rig', 0.00, 0.00)
                    ON CONFLICT (id) DO NOTHING;
                    """
                )
                cur.execute(
                    """
                    INSERT INTO pumps (
                        id, name, sector_id, model, serial_number, rated_power_kw, rated_speed_rpm,
                        rated_flow_lpm, rated_head_meters, commissioning_date, current_status, current_health_score
                    ) VALUES (%s, %s, 'sector-delta-7', 'ESP32 Rig', %s, 0.01, 2500, 4.0, 3.0, CURRENT_DATE, 'HEALTHY', 100)
                    ON CONFLICT (id) DO NOTHING;
                    """,
                    (pump_id, f"Pump {pump_id}", f"SN-{pump_id}"),
                )
            cur.execute(
                """
                INSERT INTO work_orders (id, pump_id, title, description, priority, status, due_date, estimated_hours)
                VALUES (%s, %s, %s, %s, %s, %s, NOW() + INTERVAL '2 days', %s)
                ON CONFLICT (id) DO UPDATE SET title = EXCLUDED.title, status = EXCLUDED.status, updated_at = NOW();
                """,
                (wo_id, pump_id, title[:200], desc, db_prio, db_status, est_hours),
            )
            for idx, step in enumerate(loto_steps[:6], 1):
                cur.execute(
                    """
                    INSERT INTO loto_checklists (work_order_id, step_number, step_title, is_verified)
                    VALUES (%s, %s, %s, FALSE)
                    ON CONFLICT (work_order_id, step_number) DO NOTHING;
                    """,
                    (wo_id, idx, str(step)[:250]),
                )
            conn.commit()

        return {
            "id": wo_id,
            "pumpId": pump_id,
            "title": title,
            "priority": ui_prio,
            "status": ui_status,
            "assignedTechnician": payload.get("assignedTechnician", "Unassigned"),
            "estimatedDowntimeHours": est_hours,
            "targetCompletion": payload.get("targetCompletion", "Within 48h"),
            "spareParts": payload.get("spareParts") or [],
            "safetyRequirements": payload.get("safetyRequirements") or loto_steps[0],
            "lotoSteps": loto_steps,
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }

    def update_work_order(self, wo_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        status_to_db = {"SCHEDULED": "OPEN", "IN_PROGRESS": "IN_PROGRESS", "BACKLOG": "PENDING_PARTS", "VERIFIED": "COMPLETED", "CANCELLED": "CANCELLED"}
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM work_orders WHERE id = %s;", (wo_id,))
            if not cur.fetchone():
                return None
            if "status" in updates:
                db_st = status_to_db.get(updates["status"], updates["status"])
                cur.execute("UPDATE work_orders SET status = %s, updated_at = NOW() WHERE id = %s;", (db_st, wo_id))
            if "title" in updates:
                cur.execute("UPDATE work_orders SET title = %s, updated_at = NOW() WHERE id = %s;", (updates["title"][:200], wo_id))
            conn.commit()
        orders = self.get_work_orders()
        return next((o for o in orders if o["id"] == wo_id), None)

    def delete_work_order(self, wo_id: str) -> bool:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM work_orders WHERE id = %s;", (wo_id,))
            deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    def get_settings(self) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM system_thresholds WHERE id = 1;")
            r = cur.fetchone()
        if not r:
            return {}
        return {
            "vibrationWarning": float(r["vibration_warning_mm_s"]),
            "vibrationCritical": float(r["vibration_critical_mm_s"]),
            "tempWarning": float(r["temp_warning_c"]),
            "tempCritical": float(r["temp_critical_c"]),
            "samplingRateMs": int(r["sampling_rate_ms"]),
            "alertEmail": r["alert_email"],
            "webhookUrl": r["webhook_url"],
        }

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        col_map = {
            "vibrationWarning": "vibration_warning_mm_s",
            "vibrationCritical": "vibration_critical_mm_s",
            "tempWarning": "temp_warning_c",
            "tempCritical": "temp_critical_c",
            "samplingRateMs": "sampling_rate_ms",
            "alertEmail": "alert_email",
            "webhookUrl": "webhook_url",
        }
        set_clauses = []
        params = []
        for k, v in updates.items():
            if k in col_map and v is not None:
                set_clauses.append(sql.SQL("{} = %s").format(sql.Identifier(col_map[k])))
                params.append(v)
        if set_clauses:
            with self.connect() as conn, conn.cursor() as cur:
                query = sql.SQL("UPDATE system_thresholds SET {}, updated_at = NOW() WHERE id = 1;").format(
                    sql.SQL(", ").join(set_clauses)
                )
                cur.execute(query, params)
                conn.commit()
        return self.get_settings()

    def get_rag_documents(self) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id::text, title, slug, category, total_chunks, vector_collection_name, updated_at FROM rag_documents ORDER BY category, title;")
            rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "code": r["slug"].upper(),
                "section": r["category"],
                "page": f"{r['total_chunks']} indexed chunks",
                "verifiedExcerpt": f"Indexed in ChromaDB collection '{r['vector_collection_name']}' for ISO 10816-3 / FMEA retrieval.",
            }
            for r in rows
        ]

    def save_crop_scan(self, scan: Dict[str, Any]) -> None:
        scan_id = scan.get("id") or f"scan-{uuid4().hex[:10]}"
        sector_id = scan.get("sectorId") or "sector-delta-7"
        pump_id = scan.get("pumpId") or "P-04"
        detections = scan.get("detections") or []
        top = detections[0] if detections else {}
        raw_sev = str(top.get("severity") or "MODERATE").upper()
        if raw_sev in ("LOW", "MODERATE", "HIGH", "CRITICAL"):
            sev = raw_sev
        elif "CRITICAL" in raw_sev:
            sev = "CRITICAL"
        elif "HEALTHY" in raw_sev or "MATURE" == raw_sev:
            sev = "LOW"
        elif any(k in raw_sev for k in ("STRESS", "DISEASE", "HIGH")):
            sev = "HIGH"
        else:
            sev = "MODERATE"
        conf = min(0.9999, max(0.0, float(top.get("confidence", 85.0)) / 100.0))

        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO irrigation_sectors (id, name, irrigation_type, area_hectares, target_crops, nominal_pressure_bar, nominal_flow_lpm)
                VALUES (%s, 'Primary Live Rig Sector', 'ESP32 Edge Telemetry Rig', 0.00, 'Live Crop & Pump Rig', 0.00, 0.00)
                ON CONFLICT (id) DO NOTHING;
                """,
                (sector_id,),
            )
            cur.execute("SELECT 1 FROM pumps WHERE id = %s;", (pump_id,))
            if not cur.fetchone():
                pump_id_to_save = None
            else:
                pump_id_to_save = pump_id

            cur.execute(
                """
                INSERT INTO field_crop_scans (
                    id, sector_id, associated_pump_id, image_url, primary_diagnosis,
                    confidence_score, severity_level, water_stress_correlation, detections_json
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (id) DO NOTHING;
                """,
                (
                    scan_id,
                    sector_id,
                    pump_id_to_save,
                    scan.get("imageRef", "browser-upload://live-capture"),
                    str(top.get("label") or scan.get("title") or "Crop Scan")[:100],
                    conf,
                    sev,
                    float(scan.get("waterStressScore", 0.5)),
                    json.dumps(scan, default=str),
                ),
            )
            conn.commit()

    def get_crop_scan_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, sector_id, associated_pump_id, primary_diagnosis, confidence_score, severity_level, detections_json, scanned_at
                FROM field_crop_scans
                ORDER BY scanned_at DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "sectorId": r["sector_id"],
                "pumpId": r["associated_pump_id"],
                "primaryDiagnosis": r["primary_diagnosis"],
                "confidence": round(float(r["confidence_score"]) * 100.0, 1),
                "severity": r["severity_level"],
                "scannedAt": r["scanned_at"].isoformat() if r["scanned_at"] else "",
                "details": r["detections_json"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # First-Party Visitor, Cookie, Referrer & Page-Dwell Analytics
    # ------------------------------------------------------------------
    def track_visitor_event(
        self,
        payload: Dict[str, Any],
        client_ip: str = "",
        user_agent: str = "",
    ) -> Dict[str, Any]:
        cookie_id = str(payload.get("visitor_cookie_id") or f"vid_{uuid4().hex[:16]}")[:120]
        session_id = payload.get("session_id")
        user_id = payload.get("user_id")
        event_type = str(payload.get("event_type") or "pageview")[:30]
        page_path = str(payload.get("page_path") or "/")[:255]
        page_title = str(payload.get("page_title") or "")[:200]
        referrer_raw = (payload.get("referrer") or "")[:1000]
        utm_source = (payload.get("utm_source") or "")[:120]
        utm_medium = (payload.get("utm_medium") or "")[:120]
        utm_campaign = (payload.get("utm_campaign") or "")[:120]
        duration_sec = max(0, int(payload.get("duration_seconds") or 0))
        action_name = (payload.get("action_name") or "")[:150] or None
        action_meta = payload.get("action_meta") or {}
        ua_info = parse_user_agent(user_agent)
        ref_source = classify_referrer(referrer_raw, utm_source)
        cookies_snapshot = payload.get("cookies") or {}
        consent = str(payload.get("cookie_consent") or "accepted")[:30]
        lang = str(payload.get("language") or "en")[:20]
        screen_res = str(payload.get("screen_resolution") or "")[:32]

        with self.connect() as conn, conn.cursor() as cur:
            # Find or create visitor_session
            resolved_session_id = None
            if session_id:
                cur.execute("SELECT id, user_id FROM visitor_sessions WHERE id::text = %s;", (str(session_id),))
                row = cur.fetchone()
                if row:
                    resolved_session_id = str(row["id"])

            if not resolved_session_id:
                resolved_session_id = str(uuid4())
                cur.execute(
                    """
                    INSERT INTO visitor_sessions (
                        id, visitor_cookie_id, user_id, entry_path, referrer_raw, referrer_source,
                        utm_source, utm_medium, utm_campaign, ip_address, user_agent,
                        device_type, browser, os, language, screen_resolution,
                        cookie_consent, cookies_snapshot_json, total_duration_sec, page_count
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s::jsonb, 0, 0
                    );
                    """,
                    (
                        resolved_session_id, cookie_id, user_id, page_path, referrer_raw, ref_source,
                        utm_source or None, utm_medium or None, utm_campaign or None,
                        client_ip[:64], user_agent[:600],
                        ua_info["device_type"], ua_info["browser"], ua_info["os"],
                        lang, screen_res, consent, json.dumps(cookies_snapshot),
                    ),
                )
            else:
                cur.execute(
                    """
                    UPDATE visitor_sessions
                    SET user_id = COALESCE(%s, user_id),
                        cookie_consent = %s,
                        cookies_snapshot_json = COALESCE(cookies_snapshot_json, '{}'::jsonb) || %s::jsonb,
                        total_duration_sec = total_duration_sec + %s,
                        page_count = page_count + %s,
                        last_seen_at = NOW()
                    WHERE id = %s;
                    """,
                    (
                        user_id,
                        consent,
                        json.dumps(cookies_snapshot),
                        duration_sec if event_type == "leave" else 0,
                        1 if event_type == "pageview" else 0,
                        resolved_session_id,
                    ),
                )

            if event_type == "leave":
                # Update duration of the most recent matching pageview row for this session+path
                cur.execute(
                    """
                    WITH target AS (
                        SELECT id FROM visitor_page_events
                        WHERE session_id = %s AND page_path = %s AND event_type = 'pageview'
                        ORDER BY entered_at DESC LIMIT 1
                    )
                    UPDATE visitor_page_events e
                    SET duration_seconds = GREATEST(e.duration_seconds, %s), left_at = NOW()
                    FROM target WHERE e.id = target.id;
                    """,
                    (resolved_session_id, page_path, duration_sec),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO visitor_page_events (
                        session_id, visitor_cookie_id, user_id, event_type, page_path,
                        page_title, action_name, action_meta_json, duration_seconds
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s);
                    """,
                    (
                        resolved_session_id,
                        cookie_id,
                        user_id,
                        event_type,
                        page_path,
                        page_title,
                        action_name,
                        json.dumps(action_meta),
                        duration_sec,
                    ),
                )
                if event_type == "pageview":
                    cur.execute(
                        "UPDATE visitor_sessions SET page_count = page_count + 1, last_seen_at = NOW() WHERE id = %s;",
                        (resolved_session_id,),
                    ) if not session_id else None
            conn.commit()
        return {"session_id": resolved_session_id, "visitor_cookie_id": cookie_id, "referrer_source": ref_source}

    # ------------------------------------------------------------------
    # Admin Dashboard Endpoints Data Layer
    # ------------------------------------------------------------------
    def get_site_customizations(self, include_secrets: bool = False) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM site_customizations WHERE id = 1;")
            r = cur.fetchone()
        if not r:
            base = {
                "siteTitle": "AgriPulse",
                "siteTagline": "Living Intelligence for Smart Irrigation",
                "primaryColor": "#173F35",
                "accentColor": "#C7F36B",
                "bannerEnabled": False,
                "bannerText": "",
                "bannerType": "INFO",
                "maintenanceMode": False,
                "allowPublicSignup": True,
                "showDemoLogin": False,
                "enableCookieTracker": True,
                "cookieBannerEnabled": True,
                "cookieBannerText": "AgriPulse uses first-party cookies & analytics to secure sessions, measure engagement across pages, and optimize live telemetry.",
                "enableAICopilot": True,
                "enableFieldVision": True,
                "enableWorkOrders": True,
                "enableLiveControls": True,
                "defaultLanguage": "en",
                "supportEmail": "admin@agripulse.ai",
                "footerText": "AgriPulse Cyber-Physical Platform — Live Telemetry",
                "customConfig": {},
            }
            return base if include_secrets else sanitize_customizations_for_public(base)
        base = {
            "siteTitle": r["site_title"],
            "siteTagline": r["site_tagline"],
            "primaryColor": r["primary_color"],
            "accentColor": r["accent_color"],
            "bannerEnabled": bool(r["banner_enabled"]),
            "bannerText": r["banner_text"] or "",
            "bannerType": r["banner_type"] or "INFO",
            "maintenanceMode": bool(r["maintenance_mode"]),
            "allowPublicSignup": bool(r["allow_public_signup"]),
            "showDemoLogin": bool(r["show_demo_login"]),
            "enableCookieTracker": bool(r["enable_cookie_tracker"]),
            "cookieBannerEnabled": bool(r["cookie_banner_enabled"]),
            "cookieBannerText": r["cookie_banner_text"] or "",
            "enableAICopilot": bool(r["enable_ai_copilot"]),
            "enableFieldVision": bool(r["enable_field_vision"]),
            "enableWorkOrders": bool(r["enable_work_orders"]),
            "enableLiveControls": bool(r["enable_live_controls"]),
            "defaultLanguage": r["default_language"] or "en",
            "supportEmail": r["support_email"] or "admin@agripulse.ai",
            "footerText": r["footer_text"] or "",
            "customConfig": r.get("custom_config_json") or {},
        }
        return base if include_secrets else sanitize_customizations_for_public(base)

    def update_site_customizations(self, updates: Dict[str, Any], admin_id: Optional[str] = None) -> Dict[str, Any]:
        col_map = {
            "siteTitle": "site_title",
            "siteTagline": "site_tagline",
            "primaryColor": "primary_color",
            "accentColor": "accent_color",
            "bannerEnabled": "banner_enabled",
            "bannerText": "banner_text",
            "bannerType": "banner_type",
            "maintenanceMode": "maintenance_mode",
            "allowPublicSignup": "allow_public_signup",
            "showDemoLogin": "show_demo_login",
            "enableCookieTracker": "enable_cookie_tracker",
            "cookieBannerEnabled": "cookie_banner_enabled",
            "cookieBannerText": "cookie_banner_text",
            "enableAICopilot": "enable_ai_copilot",
            "enableFieldVision": "enable_field_vision",
            "enableWorkOrders": "enable_work_orders",
            "enableLiveControls": "enable_live_controls",
            "defaultLanguage": "default_language",
            "supportEmail": "support_email",
            "footerText": "footer_text",
        }
        clauses, params = [], []
        for k, v in updates.items():
            if k in col_map and v is not None:
                clauses.append(sql.SQL("{} = %s").format(sql.Identifier(col_map[k])))
                params.append(v)
            elif k == "customConfig" and isinstance(v, dict):
                clauses.append(sql.SQL("custom_config_json = %s::jsonb"))
                params.append(json.dumps(v))
        if clauses:
            with self.connect() as conn, conn.cursor() as cur:
                query = sql.SQL("UPDATE site_customizations SET {}, updated_at = NOW() WHERE id = 1;").format(
                    sql.SQL(", ").join(clauses)
                )
                cur.execute(query, params)
                conn.commit()
            self.write_audit_log(admin_id, "UPDATE_CUSTOMIZATIONS", "site_customizations", "1", updates)
        return self.get_site_customizations()

    def get_ui_nav_items(self) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM ui_navigation_items ORDER BY sort_order ASC;")
            rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "titleAr": r["title_ar"],
                "titleEn": r["title_en"],
                "routePath": r["route_path"],
                "iconName": r["icon_name"],
                "sortOrder": int(r["sort_order"]),
                "isVisible": bool(r["is_visible"]),
                "requiredRole": r["required_role"],
            }
            for r in rows
        ]

    def update_ui_nav_item(self, item_id: str, updates: Dict[str, Any], admin_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            clauses, params = [], []
            if "isVisible" in updates:
                clauses.append(sql.SQL("is_visible = %s"))
                params.append(bool(updates["isVisible"]))
            if "titleEn" in updates:
                clauses.append(sql.SQL("title_en = %s"))
                params.append(str(updates["titleEn"])[:100])
            if "titleAr" in updates:
                clauses.append(sql.SQL("title_ar = %s"))
                params.append(str(updates["titleAr"])[:100])
            if clauses:
                params.append(item_id)
                query = sql.SQL("UPDATE ui_navigation_items SET {}, updated_at = NOW() WHERE id = %s;").format(
                    sql.SQL(", ").join(clauses)
                )
                cur.execute(query, params)
                conn.commit()
                self.write_audit_log(admin_id, "UPDATE_NAV_ITEM", "ui_navigation_items", item_id, updates)
        return self.get_ui_nav_items()

    def admin_get_analytics_summary(self) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(DISTINCT visitor_cookie_id) AS unique_cookies,
                    COUNT(*) AS total_sessions,
                    COUNT(*) FILTER (WHERE last_seen_at >= NOW() - INTERVAL '5 minutes') AS active_now,
                    COUNT(*) FILTER (WHERE user_id IS NULL) AS anonymous_sessions,
                    COUNT(*) FILTER (WHERE user_id IS NOT NULL) AS authenticated_sessions,
                    COALESCE(SUM(page_count), 0) AS total_pageviews,
                    COALESCE(ROUND(AVG(NULLIF(total_duration_sec, 0))), 0) AS avg_session_duration_sec
                FROM visitor_sessions;
                """
            )
            kpis = cur.fetchone()

            cur.execute(
                """
                SELECT referrer_source AS source, COUNT(*) AS sessions,
                       COUNT(DISTINCT visitor_cookie_id) AS unique_visitors,
                       COALESCE(ROUND(AVG(total_duration_sec)), 0) AS avg_duration_sec
                FROM visitor_sessions
                GROUP BY referrer_source
                ORDER BY sessions DESC;
                """
            )
            sources = cur.fetchall()

            cur.execute(
                """
                SELECT page_path AS path,
                       COUNT(*) FILTER (WHERE event_type = 'pageview') AS views,
                       COUNT(DISTINCT visitor_cookie_id) AS unique_visitors,
                       COALESCE(ROUND(AVG(NULLIF(duration_seconds, 0))), 0) AS avg_dwell_sec
                FROM visitor_page_events
                GROUP BY page_path
                ORDER BY views DESC
                LIMIT 25;
                """
            )
            top_pages = cur.fetchall()

            cur.execute(
                """
                SELECT vs.*, u.email AS user_email, u.full_name AS user_name
                FROM visitor_sessions vs
                LEFT JOIN users u ON u.id = vs.user_id
                ORDER BY vs.last_seen_at DESC
                LIMIT 80;
                """
            )
            sessions = cur.fetchall()

            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_users,
                    COUNT(*) FILTER (WHERE is_active) AS active_users,
                    COUNT(*) FILTER (WHERE billing_status IN ('PAID', 'ACTIVE') AND monthly_price_usd > 0) AS paying_accounts,
                    COALESCE(SUM(monthly_price_usd) FILTER (WHERE billing_status IN ('PAID', 'ACTIVE')), 0) AS mrr_usd
                FROM users;
                """
            )
            user_kpis = cur.fetchone()

            cur.execute("SELECT COALESCE(SUM(amount_usd), 0) AS total_collected FROM billing_transactions WHERE status = 'PAID';")
            rev_row = cur.fetchone()

            cur.execute("SELECT COALESCE(SUM(packets_received), 0) AS total_packets, COUNT(*) AS active_rigs FROM esp32_devices;")
            hw_row = cur.fetchone()

        return {
            "kpis": {
                "uniqueCookies": int(kpis["unique_cookies"] or 0),
                "totalSessions": int(kpis["total_sessions"] or 0),
                "activeNow": int(kpis["active_now"] or 0),
                "anonymousSessions": int(kpis["anonymous_sessions"] or 0),
                "authenticatedSessions": int(kpis["authenticated_sessions"] or 0),
                "totalPageviews": int(kpis["total_pageviews"] or 0),
                "avgSessionDurationSec": int(kpis["avg_session_duration_sec"] or 0),
                "totalUsers": int(user_kpis["total_users"] or 0),
                "activeUsers": int(user_kpis["active_users"] or 0),
                "payingAccounts": int(user_kpis["paying_accounts"] or 0),
                "mrrUsd": float(user_kpis["mrr_usd"] or 0.0),
                "totalRevenueUsd": float(rev_row["total_collected"] or 0.0),
                "esp32Packets": int(hw_row["total_packets"] or 0),
                "esp32Rigs": int(hw_row["active_rigs"] or 0),
            },
            "trafficSources": [
                {
                    "source": s["source"],
                    "sessions": int(s["sessions"]),
                    "uniqueVisitors": int(s["unique_visitors"]),
                    "avgDurationSec": int(s["avg_duration_sec"] or 0),
                }
                for s in sources
            ],
            "topPages": [
                {
                    "path": p["path"],
                    "views": int(p["views"]),
                    "uniqueVisitors": int(p["unique_visitors"]),
                    "avgDwellSec": int(p["avg_dwell_sec"] or 0),
                }
                for p in top_pages
            ],
            "recentSessions": [
                {
                    "id": str(s["id"]),
                    "cookieId": s["visitor_cookie_id"],
                    "userId": str(s["user_id"]) if s.get("user_id") else None,
                    "userEmail": s.get("user_email"),
                    "userName": s.get("user_name"),
                    "entryPath": s["entry_path"],
                    "referrerSource": s["referrer_source"],
                    "referrerRaw": s.get("referrer_raw") or "",
                    "utmSource": s.get("utm_source"),
                    "utmMedium": s.get("utm_medium"),
                    "utmCampaign": s.get("utm_campaign"),
                    "ipAddress": s.get("ip_address") or "",
                    "deviceType": s.get("device_type") or "Desktop",
                    "browser": s.get("browser") or "Unknown",
                    "os": s.get("os") or "Unknown",
                    "language": s.get("language") or "en",
                    "screenResolution": s.get("screen_resolution") or "",
                    "cookieConsent": s.get("cookie_consent") or "accepted",
                    "cookiesSnapshot": s.get("cookies_snapshot_json") or {},
                    "totalDurationSec": int(s.get("total_duration_sec") or 0),
                    "pageCount": int(s.get("page_count") or 0),
                    "startedAt": s["started_at"].isoformat() if s.get("started_at") else "",
                    "lastSeenAt": s["last_seen_at"].isoformat() if s.get("last_seen_at") else "",
                }
                for s in sessions
            ],
        }

    def admin_get_session_timeline(self, session_id: str) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT vs.*, u.email AS user_email, u.full_name AS user_name
                FROM visitor_sessions vs
                LEFT JOIN users u ON u.id = vs.user_id
                WHERE vs.id::text = %s;
                """,
                (session_id,),
            )
            sess = cur.fetchone()
            if not sess:
                return {"session": None, "events": []}
            cur.execute(
                """
                SELECT id, event_type, page_path, page_title, action_name, action_meta_json,
                       duration_seconds, entered_at, left_at
                FROM visitor_page_events
                WHERE session_id::text = %s
                ORDER BY entered_at ASC;
                """,
                (session_id,),
            )
            events = cur.fetchall()
        return {
            "session": {
                "id": str(sess["id"]),
                "cookieId": sess["visitor_cookie_id"],
                "userEmail": sess.get("user_email"),
                "userName": sess.get("user_name"),
                "referrerSource": sess["referrer_source"],
                "referrerRaw": sess.get("referrer_raw") or "",
                "deviceType": sess.get("device_type"),
                "browser": sess.get("browser"),
                "os": sess.get("os"),
                "ipAddress": sess.get("ip_address") or "",
                "cookiesSnapshot": sess.get("cookies_snapshot_json") or {},
                "totalDurationSec": int(sess.get("total_duration_sec") or 0),
                "startedAt": sess["started_at"].isoformat() if sess.get("started_at") else "",
                "lastSeenAt": sess["last_seen_at"].isoformat() if sess.get("last_seen_at") else "",
            },
            "events": [
                {
                    "id": e["id"],
                    "eventType": e["event_type"],
                    "pagePath": e["page_path"],
                    "pageTitle": e.get("page_title") or "",
                    "actionName": e.get("action_name"),
                    "actionMeta": e.get("action_meta_json") or {},
                    "durationSeconds": int(e.get("duration_seconds") or 0),
                    "enteredAt": e["entered_at"].isoformat() if e.get("entered_at") else "",
                    "leftAt": e["left_at"].isoformat() if e.get("left_at") else None,
                }
                for e in events
            ],
        }

    def admin_list_users(self) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.*, r.name AS role_name, up.assigned_sector_id, up.phone_number
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                LEFT JOIN user_profiles up ON up.user_id = u.id
                ORDER BY u.created_at DESC;
                """
            )
            rows = cur.fetchall()
        return [self._format_user_row(r) for r in rows]

    def admin_list_users_paginated(self, page: int = 1, limit: int = 50, search: str = "", role: str = "ALL") -> Dict[str, Any]:
        clean_page = max(1, int(page))
        clean_limit = max(1, min(100, int(limit)))
        offset = (clean_page - 1) * clean_limit
        q = f"%{search.strip().lower()}%" if search.strip() else None
        role_filter = None if not role or role == "ALL" else role.strip().upper()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                WHERE (%s::text IS NULL OR LOWER(u.email) LIKE %s OR LOWER(u.full_name) LIKE %s)
                  AND (%s::text IS NULL OR r.name = %s);
                """,
                (q, q, q, role_filter, role_filter),
            )
            total = int((cur.fetchone() or {}).get("cnt") or 0)
            cur.execute(
                """
                SELECT u.*, r.name AS role_name, up.assigned_sector_id, up.phone_number
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                LEFT JOIN user_profiles up ON up.user_id = u.id
                WHERE (%s::text IS NULL OR LOWER(u.email) LIKE %s OR LOWER(u.full_name) LIKE %s)
                  AND (%s::text IS NULL OR r.name = %s)
                ORDER BY u.created_at DESC
                LIMIT %s OFFSET %s;
                """,
                (q, q, q, role_filter, role_filter, clean_limit, offset),
            )
            rows = cur.fetchall()
        return {
            "items": [self._format_user_row(r) for r in rows],
            "total": total,
            "page": clean_page,
            "limit": clean_limit,
            "totalPages": max(1, (total + clean_limit - 1) // clean_limit),
        }

    def admin_list_visitors_paginated(self, page: int = 1, limit: int = 50, search: str = "", source: str = "ALL") -> Dict[str, Any]:
        clean_page = max(1, int(page))
        clean_limit = max(1, min(100, int(limit)))
        offset = (clean_page - 1) * clean_limit
        q = f"%{search.strip().lower()}%" if search.strip() else None
        src_filter = None if not source or source == "ALL" else source.strip()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM visitor_sessions vs
                LEFT JOIN users u ON u.id = vs.user_id
                WHERE (%s::text IS NULL OR LOWER(vs.visitor_cookie_id) LIKE %s OR LOWER(COALESCE(u.email,'')) LIKE %s OR LOWER(COALESCE(vs.entry_path,'')) LIKE %s OR LOWER(COALESCE(vs.ip_address,'')) LIKE %s)
                  AND (%s::text IS NULL OR vs.referrer_source = %s);
                """,
                (q, q, q, q, q, src_filter, src_filter),
            )
            total = int((cur.fetchone() or {}).get("cnt") or 0)
            cur.execute(
                """
                SELECT vs.*, u.email AS user_email, u.full_name AS user_name
                FROM visitor_sessions vs
                LEFT JOIN users u ON u.id = vs.user_id
                WHERE (%s::text IS NULL OR LOWER(vs.visitor_cookie_id) LIKE %s OR LOWER(COALESCE(u.email,'')) LIKE %s OR LOWER(COALESCE(vs.entry_path,'')) LIKE %s OR LOWER(COALESCE(vs.ip_address,'')) LIKE %s)
                  AND (%s::text IS NULL OR vs.referrer_source = %s)
                ORDER BY vs.last_seen_at DESC
                LIMIT %s OFFSET %s;
                """,
                (q, q, q, q, q, src_filter, src_filter, clean_limit, offset),
            )
            sessions = cur.fetchall()
        return {
            "items": [
                {
                    "id": str(s["id"]),
                    "cookieId": s["visitor_cookie_id"],
                    "userId": str(s["user_id"]) if s.get("user_id") else None,
                    "userEmail": s.get("user_email"),
                    "userName": s.get("user_name"),
                    "entryPath": s["entry_path"],
                    "referrerSource": s["referrer_source"],
                    "referrerRaw": s.get("referrer_raw") or "",
                    "ipAddress": s.get("ip_address") or "",
                    "deviceType": s.get("device_type") or "Desktop",
                    "browser": s.get("browser") or "Unknown",
                    "os": s.get("os") or "Unknown",
                    "cookieConsent": s.get("cookie_consent") or "accepted",
                    "totalDurationSec": int(s.get("total_duration_sec") or 0),
                    "pageCount": int(s.get("page_count") or 0),
                    "startedAt": s["started_at"].isoformat() if s.get("started_at") else "",
                    "lastSeenAt": s["last_seen_at"].isoformat() if s.get("last_seen_at") else "",
                }
                for s in sessions
            ],
            "total": total,
            "page": clean_page,
            "limit": clean_limit,
            "totalPages": max(1, (total + clean_limit - 1) // clean_limit),
        }

    def admin_update_user(self, user_id: str, updates: Dict[str, Any], admin_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.email, u.is_active, r.name AS role_name
                FROM users u
                LEFT JOIN roles r ON r.id = u.role_id
                WHERE u.id = %s;
                """,
                (user_id,),
            )
            target = cur.fetchone()
            if not target:
                return None

            target_email = (target["email"] or "").strip().lower()
            is_owner_target = target_email == OWNER_EMAIL
            is_self_target = admin_id is not None and str(admin_id) == str(target["id"])

            if is_owner_target:
                if "role" in updates and str(updates["role"]).upper() != "SUPER_ADMIN":
                    raise PermissionError("Primary platform owner role cannot be downgraded.")
                if "isActive" in updates and not bool(updates["isActive"]):
                    raise PermissionError("Primary platform owner account cannot be deactivated.")

            if is_self_target:
                if "role" in updates and str(updates["role"]).upper() not in ("SUPER_ADMIN", "OPERATIONS_ADMIN", "ADMIN"):
                    raise PermissionError("Cannot downgrade your own active administrator role.")
                if "isActive" in updates and not bool(updates["isActive"]):
                    raise PermissionError("Cannot deactivate your own active administrator account.")

            clauses, params = [], []
            revoke_sessions = False
            if "fullName" in updates or "name" in updates:
                clauses.append(sql.SQL("full_name = %s"))
                params.append((updates.get("fullName") or updates.get("name"))[:150])
            if "isActive" in updates:
                clauses.append(sql.SQL("is_active = %s"))
                params.append(bool(updates["isActive"]))
                if not bool(updates["isActive"]):
                    revoke_sessions = True
            if "role" in updates:
                cur.execute("SELECT id FROM roles WHERE name = %s;", (updates["role"],))
                rrow = cur.fetchone()
                if rrow:
                    clauses.append(sql.SQL("role_id = %s"))
                    params.append(rrow["id"])
                    if str(updates["role"]).upper() != str(target.get("role_name") or "").upper():
                        revoke_sessions = True
            if "planTier" in updates:
                clauses.append(sql.SQL("plan_tier = %s"))
                params.append(str(updates["planTier"])[:30])
            if "billingStatus" in updates:
                clauses.append(sql.SQL("billing_status = %s"))
                params.append(str(updates["billingStatus"])[:30])
            if "monthlyPriceUsd" in updates:
                clauses.append(sql.SQL("monthly_price_usd = %s"))
                params.append(float(updates["monthlyPriceUsd"]))
            if "notes" in updates:
                clauses.append(sql.SQL("notes = %s"))
                params.append(updates["notes"])
            if "newPassword" in updates and updates["newPassword"]:
                clauses.append(sql.SQL("password_hash = %s"))
                params.append(hash_password(str(updates["newPassword"])))
                revoke_sessions = True
            if "permissions" in updates:
                norm_perms = normalize_permissions(updates["permissions"])
                if is_owner_target:
                    norm_perms["canAccessAdmin"] = True
                clauses.append(sql.SQL("permissions_json = %s::jsonb"))
                params.append(json.dumps(norm_perms))
            if isinstance(updates.get("settings"), dict):
                clauses.append(sql.SQL("user_settings_json = COALESCE(user_settings_json, '{}'::jsonb) || %s::jsonb"))
                params.append(json.dumps(updates["settings"]))

            if revoke_sessions:
                clauses.append(sql.SQL("token_version = COALESCE(token_version, 1) + 1"))

            if clauses:
                params.append(user_id)
                query = sql.SQL("UPDATE users SET {}, updated_at = NOW() WHERE id = %s;").format(
                    sql.SQL(", ").join(clauses)
                )
                cur.execute(query, params)
                conn.commit()
                self.write_audit_log(admin_id, "ADMIN_UPDATE_USER", "users", user_id, {k: v for k, v in updates.items() if k != "newPassword"})
        return self.get_user_by_id(user_id)

    def admin_delete_user(self, user_id: str, admin_id: Optional[str] = None) -> bool:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s AND LOWER(email) <> %s;", (user_id, OWNER_EMAIL))
            deleted = cur.rowcount > 0
            conn.commit()
        if deleted:
            self.write_audit_log(admin_id, "ADMIN_DELETE_USER", "users", user_id, {})
        return deleted

    def admin_list_billing_transactions(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT b.*, u.email AS user_email, u.full_name AS user_name
                FROM billing_transactions b
                LEFT JOIN users u ON u.id = b.user_id
                ORDER BY b.created_at DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "userId": str(r["user_id"]),
                "userEmail": r.get("user_email") or "",
                "userName": r.get("user_name") or "",
                "planTier": r["plan_tier"],
                "amountUsd": float(r["amount_usd"]),
                "currency": r.get("currency") or "USD",
                "status": r["status"],
                "paymentMethod": r.get("payment_method") or "Manual",
                "referenceCode": r.get("reference_code") or "",
                "periodStart": r["period_start"].isoformat() if r.get("period_start") else "",
                "periodEnd": r["period_end"].isoformat() if r.get("period_end") else "",
                "notes": r.get("notes") or "",
                "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
            }
            for r in rows
        ]

    def admin_record_payment(self, payload: Dict[str, Any], admin_id: Optional[str] = None) -> Dict[str, Any]:
        tx_id = str(uuid4())
        user_id = str(payload["userId"])
        plan = str(payload.get("planTier") or "PRO")
        amount = float(payload.get("amountUsd") or 0.0)
        tx_status = str(payload.get("status") or "PAID").upper()
        method = str(payload.get("paymentMethod") or "Card / Manual")
        ref = str(payload.get("referenceCode") or f"INV-{secrets.token_hex(3).upper()}")
        notes = payload.get("notes") or ""

        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO billing_transactions (
                    id, user_id, plan_tier, amount_usd, status, payment_method, reference_code, recorded_by, notes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (tx_id, user_id, plan, amount, tx_status, method, ref, admin_id, notes),
            )
            if tx_status == "PAID":
                cur.execute(
                    """
                    UPDATE users
                    SET plan_tier = %s,
                        billing_status = 'PAID',
                        monthly_price_usd = %s,
                        next_billing_date = NOW() + INTERVAL '30 days',
                        updated_at = NOW()
                    WHERE id = %s;
                    """,
                    (plan, amount, user_id),
                )
            conn.commit()
        self.write_audit_log(admin_id, "RECORD_PAYMENT", "billing_transactions", tx_id, {"userId": user_id, "plan": plan, "amount": amount})
        return {"id": tx_id, "referenceCode": ref, "status": tx_status}

    def admin_get_esp32_devices(self) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM esp32_devices ORDER BY last_seen_at DESC;")
            rows = cur.fetchall()
        return [
            {
                "deviceId": r["device_id"],
                "pumpId": r.get("pump_id") or "",
                "firmwareVersion": r.get("firmware_version") or "",
                "lastRssi": r.get("last_rssi"),
                "lastIp": r.get("last_ip") or "",
                "packetsReceived": int(r.get("packets_received") or 0),
                "lastPayload": r.get("last_payload_json") or {},
                "lastSeenAt": r["last_seen_at"].isoformat() if r.get("last_seen_at") else "",
            }
            for r in rows
        ]

    def admin_get_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.*, u.email AS actor_email
                FROM audit_logs a
                LEFT JOIN users u ON u.id = a.user_id
                ORDER BY a.created_at DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "actorEmail": r.get("actor_email") or "system",
                "action": r["action"],
                "entityType": r["entity_type"],
                "entityId": r["entity_id"],
                "newValues": r.get("new_values") or {},
                "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
            }
            for r in rows
        ]

    def admin_purge_data(self, scope: str, admin_id: Optional[str] = None) -> Dict[str, Any]:
        allowed_scopes = {
            "telemetry": ["sensor_telemetry", "weibull_predictions", "esp32_devices"],
            "alerts": ["telemetry_alerts"],
            "work_orders": ["loto_checklists", "work_orders"],
            "crop_scans": ["field_crop_scans"],
            "visitors": ["visitor_page_events", "visitor_sessions"],
            "all_operational": [
                "loto_checklists",
                "work_orders",
                "telemetry_alerts",
                "field_crop_scans",
                "sensor_telemetry",
                "weibull_predictions",
                "esp32_devices",
                "pumps",
            ],
        }
        tables = allowed_scopes.get(scope)
        if not tables:
            raise ValueError(f"Unsupported purge scope: {scope}")
        with self.connect() as conn, conn.cursor() as cur:
            for tbl in tables:
                cur.execute(sql.SQL("DELETE FROM {};").format(sql.Identifier(tbl)))
            conn.commit()
        self.write_audit_log(admin_id, "PURGE_DATA", "database", scope, {"tablesCleared": tables})
        return {"scope": scope, "tablesCleared": tables}

    def write_audit_log(
        self,
        user_id: Optional[str],
        action: str,
        entity_type: str,
        entity_id: str,
        new_values: Optional[Dict[str, Any]] = None,
    ) -> None:
        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit_logs (user_id, action, entity_type, entity_id, new_values)
                    VALUES (%s, %s, %s, %s, %s::jsonb);
                    """,
                    (user_id, action[:30], entity_type[:50], str(entity_id)[:100], json.dumps(new_values or {}, default=str)),
                )
                conn.commit()
        except Exception as e:
            logger.debug(f"Audit log skipped: {e}")

    # ------------------------------------------------------------------
    # System Alerts, Breach Reports, Background Jobs, WhatsApp & DSAR
    # ------------------------------------------------------------------
    def record_system_alert(
        self,
        source: str,
        severity: str,
        title: str,
        summary_ar: str,
        details: Optional[Dict[str, Any]] = None,
        dedupe_key: Optional[str] = None,
        dedupe_window_seconds: int = 1800,
    ) -> Dict[str, Any]:
        with self.connect() as conn, conn.cursor() as cur:
            if dedupe_key:
                cur.execute(
                    """
                    SELECT id FROM system_alerts
                    WHERE dedupe_key = %s
                      AND is_resolved = FALSE
                      AND created_at > NOW() - (%s * INTERVAL '1 second')
                    ORDER BY created_at DESC LIMIT 1;
                    """,
                    (dedupe_key[:160], int(max(60, dedupe_window_seconds))),
                )
                existing = cur.fetchone()
                if existing:
                    return {"inserted": False, "id": str(existing["id"])}

            aid = str(uuid4())
            cur.execute(
                """
                INSERT INTO system_alerts (id, source, severity, title, summary_ar, details_json, dedupe_key)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s);
                """,
                (
                    aid,
                    source[:80],
                    severity[:20],
                    title[:255],
                    summary_ar,
                    json.dumps(details or {}, default=str),
                    (dedupe_key or "")[:160] or None,
                ),
            )
            conn.commit()
        return {"inserted": True, "id": aid}

    def list_system_alerts(self, limit: int = 50, unresolved_only: bool = False) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            if unresolved_only:
                cur.execute(
                    "SELECT * FROM system_alerts WHERE is_resolved = FALSE ORDER BY created_at DESC LIMIT %s;",
                    (min(200, int(limit)),),
                )
            else:
                cur.execute(
                    "SELECT * FROM system_alerts ORDER BY is_resolved ASC, created_at DESC LIMIT %s;",
                    (min(200, int(limit)),),
                )
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "source": r["source"],
                "severity": r["severity"],
                "title": r["title"],
                "summaryAr": r.get("summary_ar") or "",
                "details": r.get("details_json") or {},
                "dedupeKey": r.get("dedupe_key") or "",
                "isResolved": bool(r.get("is_resolved", False)),
                "resolvedAt": r["resolved_at"].isoformat() if r.get("resolved_at") else None,
                "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
            }
            for r in rows
        ]

    def resolve_system_alert(self, alert_id: str, admin_id: Optional[str] = None) -> bool:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE system_alerts
                SET is_resolved = TRUE, resolved_by = %s, resolved_at = NOW(), updated_at = NOW()
                WHERE id::text = %s;
                """,
                (admin_id, str(alert_id)),
            )
            updated = cur.rowcount > 0
            conn.commit()
        if updated:
            self.write_audit_log(admin_id, "RESOLVE_SYSTEM_ALERT", "system_alerts", alert_id, {})
        return updated

    def create_breach_report(
        self,
        reporter_email: str,
        description: str,
        reporter_name: str = "",
        category: str = "suspected_leak",
        affected_scope: str = "",
        reporter_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rid = str(uuid4())
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO data_breach_reports (
                    id, reporter_user_id, reporter_email, reporter_name, category, description, affected_scope
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, status, sla_deadline_at, created_at;
                """,
                (
                    rid,
                    reporter_user_id,
                    reporter_email[:255],
                    reporter_name[:150],
                    category[:80],
                    description[:4000],
                    affected_scope[:500],
                ),
            )
            r = cur.fetchone()
            conn.commit()
        return {
            "id": str(r["id"]),
            "status": r["status"],
            "slaDeadlineAt": r["sla_deadline_at"].isoformat() if r.get("sla_deadline_at") else "",
            "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
        }

    def list_breach_reports(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM data_breach_reports ORDER BY created_at DESC LIMIT %s;",
                (min(200, int(limit)),),
            )
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "reporterEmail": r["reporter_email"],
                "reporterName": r.get("reporter_name") or "",
                "category": r["category"],
                "description": r["description"],
                "affectedScope": r.get("affected_scope") or "",
                "status": r["status"],
                "slaDeadlineAt": r["sla_deadline_at"].isoformat() if r.get("sla_deadline_at") else "",
                "adminNotes": r.get("admin_notes") or "",
                "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
            }
            for r in rows
        ]

    def update_breach_report_status(
        self,
        report_id: str,
        status_val: str,
        admin_notes: str = "",
        admin_id: Optional[str] = None,
    ) -> bool:
        clean_status = status_val.strip().upper()
        if clean_status not in ("OPEN", "INVESTIGATING", "CONTAINED", "RESOLVED", "FALSE_ALARM"):
            raise ValueError("Unsupported breach status.")
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE data_breach_reports
                SET status = %s, admin_notes = %s, handled_by = %s, updated_at = NOW()
                WHERE id::text = %s;
                """,
                (clean_status, admin_notes[:2000], admin_id, str(report_id)),
            )
            updated = cur.rowcount > 0
            conn.commit()
        if updated:
            self.write_audit_log(admin_id, "UPDATE_BREACH_REPORT", "data_breach_reports", report_id, {"status": clean_status})
        return updated

    def enqueue_background_job(
        self,
        job_type: str,
        payload: Dict[str, Any],
        dedupe_key: Optional[str] = None,
    ) -> str:
        jid = str(uuid4())
        with self.connect() as conn, conn.cursor() as cur:
            if dedupe_key:
                cur.execute(
                    """
                    SELECT id FROM background_jobs
                    WHERE dedupe_key = %s AND status IN ('pending', 'retry')
                    LIMIT 1;
                    """,
                    (dedupe_key[:160],),
                )
                existing = cur.fetchone()
                if existing:
                    return str(existing["id"])
            cur.execute(
                """
                INSERT INTO background_jobs (id, job_type, payload_json, dedupe_key)
                VALUES (%s, %s, %s::jsonb, %s);
                """,
                (jid, job_type[:60], json.dumps(payload or {}, default=str), (dedupe_key or "")[:160] or None),
            )
            conn.commit()
        return jid

    def process_background_jobs(self, whatsapp_sender: Any, limit: int = 20) -> Dict[str, int]:
        """Drains pending jobs while skipping stale (>2h) and already-sent duplicate WhatsApp notifications."""
        summary = {"processed": 0, "skippedStale": 0, "skippedDuplicate": 0, "failed": 0}
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM background_jobs
                WHERE status IN ('pending', 'retry')
                ORDER BY created_at ASC
                LIMIT %s;
                """,
                (min(50, int(limit)),),
            )
            jobs = cur.fetchall()

            for job in jobs:
                jid = job["id"]
                created_at = job["created_at"]
                age_sec = (datetime.now(timezone.utc) - created_at).total_seconds() if created_at else 0
                dkey = job.get("dedupe_key")

                if job["job_type"] == "whatsapp_alert":
                    if age_sec > 7200:
                        cur.execute(
                            "UPDATE background_jobs SET status = 'skipped', last_error = 'stale_whatsapp_skipped', processed_at = NOW() WHERE id = %s;",
                            (jid,),
                        )
                        summary["skippedStale"] += 1
                        continue
                    if dkey and self.was_whatsapp_recently_sent(dkey, hours=6):
                        cur.execute(
                            "UPDATE background_jobs SET status = 'skipped', last_error = 'already_sent_dedupe', processed_at = NOW() WHERE id = %s;",
                            (jid,),
                        )
                        summary["skippedDuplicate"] += 1
                        continue

                    payload = job.get("payload_json") or {}
                    res = whatsapp_sender(payload.get("to", ""), payload.get("text", ""))
                    if res.get("sent"):
                        cur.execute(
                            "UPDATE background_jobs SET status = 'completed', attempts = attempts + 1, processed_at = NOW() WHERE id = %s;",
                            (jid,),
                        )
                        self.log_whatsapp_notification(
                            payload.get("to", ""),
                            payload.get("category", "queued"),
                            str(payload.get("text", ""))[:300],
                            dkey or "",
                            "sent",
                            "",
                        )
                        summary["processed"] += 1
                    else:
                        attempts = int(job.get("attempts") or 0) + 1
                        next_status = "failed" if attempts >= 3 else "retry"
                        cur.execute(
                            "UPDATE background_jobs SET status = %s, attempts = %s, last_error = %s WHERE id = %s;",
                            (next_status, attempts, str(res.get("reason") or "send_failed")[:250], jid),
                        )
                        summary["failed"] += 1
                else:
                    cur.execute(
                        "UPDATE background_jobs SET status = 'completed', attempts = attempts + 1, processed_at = NOW() WHERE id = %s;",
                        (jid,),
                    )
                    summary["processed"] += 1
            conn.commit()
        return summary

    def was_whatsapp_recently_sent(self, dedupe_key: str, hours: int = 6) -> bool:
        if not dedupe_key:
            return False
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM whatsapp_notifications
                WHERE dedupe_key = %s
                  AND status = 'sent'
                  AND created_at > NOW() - (%s * INTERVAL '1 hour')
                LIMIT 1;
                """,
                (dedupe_key[:160], int(max(1, hours))),
            )
            return cur.fetchone() is not None

    def log_whatsapp_notification(
        self,
        recipient: str,
        category: str,
        message_preview: str,
        dedupe_key: str,
        status: str,
        error_message: str = "",
    ) -> None:
        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO whatsapp_notifications (recipient, category, message_preview, dedupe_key, status, error_message)
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (
                        str(recipient)[:64],
                        str(category)[:80],
                        str(message_preview)[:400],
                        str(dedupe_key or "")[:160] or None,
                        str(status)[:30],
                        str(error_message or "")[:250],
                    ),
                )
                conn.commit()
        except Exception as e:
            logger.debug(f"WhatsApp log insert failed: {e}")

    def list_whatsapp_notifications(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM whatsapp_notifications ORDER BY created_at DESC LIMIT %s;", (min(200, int(limit)),))
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "recipient": r["recipient"],
                "category": r["category"],
                "messagePreview": r.get("message_preview") or "",
                "status": r["status"],
                "errorMessage": r.get("error_message") or "",
                "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
            }
            for r in rows
        ]

    def get_watchdog_snapshot(self) -> Dict[str, Any]:
        """Returns compact sanitized diagnostic metrics for CRON_SECRET watchdog probes."""
        t0 = time.monotonic()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1;")
            db_latency_ms = round((time.monotonic() - t0) * 1000, 1)

            cur.execute(
                """
                SELECT id, source, severity, title, summary_ar, created_at
                FROM system_alerts
                WHERE is_resolved = FALSE
                ORDER BY created_at DESC
                LIMIT 25;
                """
            )
            open_alerts = [
                {
                    "id": str(r["id"]),
                    "source": r["source"],
                    "severity": r["severity"],
                    "title": r["title"],
                    "summaryAr": r.get("summary_ar") or "",
                    "createdAt": r["created_at"].isoformat() if r.get("created_at") else "",
                }
                for r in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT status, COUNT(*) AS cnt
                FROM background_jobs
                WHERE status IN ('pending', 'retry', 'failed')
                GROUP BY status;
                """
            )
            bg_counts = {r["status"]: int(r["cnt"]) for r in cur.fetchall()}

            cur.execute("SELECT COUNT(*) AS cnt FROM security_rate_limits WHERE blocked_until > NOW();")
            active_blocks = int((cur.fetchone() or {}).get("cnt") or 0)

            cur.execute("SELECT COUNT(*) AS cnt FROM data_breach_reports WHERE status IN ('OPEN', 'INVESTIGATING');")
            open_breaches = int((cur.fetchone() or {}).get("cnt") or 0)

            cur.execute(
                """
                SELECT COUNT(*) AS rigs,
                       COUNT(*) FILTER (WHERE last_seen_at > NOW() - INTERVAL '15 minutes') AS active_recent,
                       MAX(last_seen_at) AS latest_packet_at
                FROM esp32_devices;
                """
            )
            esp = cur.fetchone() or {}

            cur.execute(
                """
                SELECT COUNT(*) AS pumps_total,
                       COUNT(*) FILTER (WHERE current_status = 'CRITICAL') AS pumps_critical
                FROM pumps;
                """
            )
            pumps = cur.fetchone() or {}

        return {
            "ok": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "dbLatencyMs": db_latency_ms,
            "openAlerts": open_alerts,
            "backgroundJobs": {
                "pending": bg_counts.get("pending", 0),
                "retry": bg_counts.get("retry", 0),
                "failed": bg_counts.get("failed", 0),
            },
            "hardware": {
                "esp32Rigs": int(esp.get("rigs") or 0),
                "esp32Active15m": int(esp.get("active_recent") or 0),
                "latestPacketAt": esp["latest_packet_at"].isoformat() if esp.get("latest_packet_at") else None,
                "pumpsTotal": int(pumps.get("pumps_total") or 0),
                "pumpsCritical": int(pumps.get("pumps_critical") or 0),
            },
            "security": {
                "activeRateLimitBlocks": active_blocks,
                "openBreachReportsCount": open_breaches,
            },
        }

    def export_user_dsar_data(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Exports the user's personal profile, consent records, sessions, and audit history."""
        user = self.get_user_by_id(user_id)
        if not user:
            return None
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, entry_path, referrer_source, device_type, started_at, last_seen_at FROM visitor_sessions WHERE user_id::text = %s ORDER BY started_at DESC LIMIT 100;",
                (str(user_id),),
            )
            sessions = cur.fetchall()
            cur.execute(
                "SELECT action, entity_type, entity_id, created_at FROM audit_logs WHERE user_id::text = %s ORDER BY created_at DESC LIMIT 100;",
                (str(user_id),),
            )
            audits = cur.fetchall()
            cur.execute(
                "SELECT id, plan_tier, amount_usd, currency, status, created_at FROM billing_transactions WHERE user_id::text = %s ORDER BY created_at DESC LIMIT 50;",
                (str(user_id),),
            )
            billing = cur.fetchall()
        return {
            "exportedAt": datetime.now(timezone.utc).isoformat(),
            "profile": user,
            "visitorSessions": [dict(s) for s in sessions],
            "auditLogs": [dict(a) for a in audits],
            "billingHistory": [dict(b) for b in billing],
        }

    def delete_or_anonymize_user_dsar(self, user_id: str) -> Dict[str, Any]:
        """Handles DSAR deletion while preserving financial accounting logs and protecting owner."""
        user = self.get_user_by_id(user_id)
        if not user:
            raise ValueError("Account not found.")
        if user.get("isOwner") or user["email"].strip().lower() == OWNER_EMAIL:
            raise PermissionError("Primary owner account cannot be deleted via self-service DSAR.")
        with self.connect() as conn, conn.cursor() as cur:
            # Remove linked visitor sessions PII cleanly while retaining anonymized billing rows if required
            cur.execute("UPDATE visitor_sessions SET user_id = NULL, ip_address = NULL WHERE user_id::text = %s;", (str(user_id),))
            cur.execute("SELECT COUNT(*) AS cnt FROM billing_transactions WHERE user_id::text = %s;", (str(user_id),))
            has_billing = int((cur.fetchone() or {}).get("cnt") or 0) > 0
            if has_billing:
                anon_email = f"deleted-{secrets.token_hex(6)}@anonymized.local"
                cur.execute(
                    """
                    UPDATE users
                    SET email = %s,
                        full_name = 'Deleted Account',
                        password_hash = %s,
                        google_sub = NULL,
                        avatar_url = NULL,
                        two_factor_enabled = FALSE,
                        two_factor_secret = NULL,
                        is_active = FALSE,
                        token_version = COALESCE(token_version, 1) + 1,
                        consent_analytics = FALSE,
                        consent_marketing = FALSE,
                        consent_ai_training = FALSE,
                        updated_at = NOW()
                    WHERE id::text = %s;
                    """,
                    (anon_email, hash_password(secrets.token_urlsafe(32)), str(user_id)),
                )
                cur.execute("UPDATE user_profiles SET phone_number = NULL, bio = NULL WHERE user_id::text = %s;", (str(user_id),))
                mode = "anonymized_for_accounting"
            else:
                cur.execute("DELETE FROM users WHERE id::text = %s;", (str(user_id),))
                mode = "deleted"
            conn.commit()
        return {"deleted": True, "mode": mode}


db = NeonDatabase()
