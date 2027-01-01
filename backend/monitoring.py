"""
AgriPulse Production Monitoring, Operational Alerting, Deduplication & WhatsApp Pro Client.
Implements L1 cooldown + L2 DB deduplication, plain-language Arabic formatting,
stale/duplicate background job skipping, and optional critical GitHub Actions escalation.
"""

from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger("agripulse.monitoring")

SEVERITY_LEVELS = ("info", "warn", "error", "critical")
MAX_COOLDOWN_ENTRIES = 500
_alert_cooldown_cache: Dict[str, float] = {}
_last_workflow_dispatch_at: float = 0.0
_cached_wa_token: Dict[str, Any] = {"url": "", "token": "", "fetched_at": 0.0}

_SOURCE_LABELS_AR: Dict[str, str] = {
    "client.error": "خطأ في واجهة الموقع لأحد المستخدمين",
    "client.rejection": "مشكلة تحميل أو اتصال في المتصفح",
    "client.lcp": "بطء ملحوظ في فتح إحدى صفحات الموقع",
    "auth.bruteForceBlocked": "تم إيقاف محاولات دخول متكررة ومشبوهة",
    "security.invalidToken": "تم رفض محاولة وصول بتوكن غير صالح",
    "security.uploadBlocked": "تم منع رفع ملف غير مطابق أو غير آمن",
    "security.breachReport": "ورد بلاغ أمني أو بلاغ اشتباه تسريب بيانات (مهلة 48 ساعة)",
    "system.dbError": "تعذّر مؤقت في الاتصال بقاعدة البيانات",
    "pump.critical": "تنبيه تشغيل حرج في أحد المضخات الميدانية",
    "watchdog.test": "رسالة اختبار من نظام المراقبة والأمان",
}

_SEVERITY_BADGE_AR: Dict[str, str] = {
    "info": "🟢 *ممتاز — AgriPulse*",
    "warn": "🟡 *تنبيه بسيط — AgriPulse*",
    "error": "🔴 *مهم — AgriPulse*",
    "critical": "🚨 *خطر عاجل — AgriPulse*",
}


def clear_monitoring_caches() -> None:
    """Resets in-memory alert deduplication and WhatsApp auth caches (used by tests)."""
    global _last_workflow_dispatch_at
    _alert_cooldown_cache.clear()
    _last_workflow_dispatch_at = 0.0
    _cached_wa_token.update({"url": "", "token": "", "fetched_at": 0.0})


def claim_cooldown_slot(key: Optional[str], window_seconds: int) -> bool:
    """Returns True if alert should fire now, enforcing bounded L1 deduplication."""
    if not key or window_seconds <= 0:
        return True
    now = time.time()
    expires_at = _alert_cooldown_cache.get(key, 0.0)
    if expires_at > now:
        return False

    if len(_alert_cooldown_cache) >= MAX_COOLDOWN_ENTRIES:
        expired = [k for k, exp in _alert_cooldown_cache.items() if exp <= now]
        for k in expired:
            _alert_cooldown_cache.pop(k, None)
        if len(_alert_cooldown_cache) >= MAX_COOLDOWN_ENTRIES:
            oldest_key = next(iter(_alert_cooldown_cache), None)
            if oldest_key:
                _alert_cooldown_cache.pop(oldest_key, None)

    _alert_cooldown_cache[key] = now + float(window_seconds)
    return True


def normalize_whatsapp_base_url(raw_url: Optional[str]) -> str:
    """Normalizes WhatsApp Pro base URL, defaulting bare hostnames to https://."""
    cleaned = str(raw_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if not re.match(r"^https?://", cleaned, flags=re.IGNORECASE):
        cleaned = f"https://{cleaned}"
    return cleaned


def normalize_egypt_phone(phone: Optional[str]) -> str:
    """Normalizes 11-digit Egyptian mobile numbers (01...) to international 201... format."""
    digits = re.sub(r"\D+", "", str(phone or ""))
    if not digits:
        return ""
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("01"):
        return f"20{digits[1:]}"
    return digits


def resolve_whatsapp_config(db_custom_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Resolves WhatsApp Pro server config from DB overrides + server env vars without exposing secrets."""
    cfg_wa = (db_custom_config or {}).get("whatsappConfig") or {}
    raw_url = (
        cfg_wa.get("url")
        or os.getenv("WHATSAPP_PRO_URL")
        or os.getenv("WHATSAPP_CRM_URL")
        or ""
    )
    email = (
        cfg_wa.get("email")
        or os.getenv("WHATSAPP_PRO_EMAIL")
        or os.getenv("WHATSAPP_CRM_EMAIL")
        or ""
    ).strip()
    password = (
        cfg_wa.get("password")
        or os.getenv("WHATSAPP_PRO_PASSWORD")
        or os.getenv("WHATSAPP_CRM_PASSWORD")
        or ""
    ).strip()
    recipient = (
        cfg_wa.get("adminPhone")
        or os.getenv("ADMIN_WHATSAPP_TO")
        or os.getenv("ADMIN_ALERT_WHATSAPP")
        or os.getenv("WHATSAPP_CRM_TO")
        or ""
    ).strip()

    base_url = normalize_whatsapp_base_url(raw_url)
    normalized_to = normalize_egypt_phone(recipient)
    enabled_flag = cfg_wa.get("enabled")
    is_enabled = True if enabled_flag is None else bool(enabled_flag)

    return {
        "enabled": is_enabled and bool(base_url and email and password and normalized_to),
        "configured": bool(base_url and email and password),
        "baseUrl": base_url,
        "email": email,
        "password": password,
        "recipient": normalized_to,
        "autoAlertCritical": bool(cfg_wa.get("autoAlertCritical", True)),
        "autoAlertSecurity": bool(cfg_wa.get("autoAlertSecurity", True)),
    }


def _strip_technical_jargon(text: str, max_len: int = 180) -> str:
    cleaned = re.sub(r"https?://\S+", "[رابط]", str(text or ""))
    cleaned = re.sub(r"(?i)(traceback|stack|postgres(?:ql)?://\S+|password=\S+|token=\S+)", "[بيانات محمية]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def format_plain_arabic_alert(
    source: str,
    severity: str,
    title: str = "",
    summary_ar: str = "",
) -> str:
    """Formats a concise, plain-language Arabic notification suitable for project owners."""
    sev = severity if severity in _SEVERITY_BADGE_AR else "warn"
    badge = _SEVERITY_BADGE_AR[sev]
    site_url = os.getenv("PUBLIC_SITE_URL", "https://agripulse-2026.vercel.app")
    topic = _SOURCE_LABELS_AR.get(source, title or "ملاحظة في تشغيل المنصة")
    detail = _strip_technical_jargon(summary_ar or title or topic)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if sev == "critical":
        status_line = "يوجد تنبيه عاجل يحتاج متابعة سريعة للخدمة."
        next_line = "المطلوب منك: افتح لوحة التحكم قسم الأمان أو راجع حالة الخادم."
    elif sev == "error":
        status_line = "تم رصد مشكلة أو محاولة تم إيقافها تلقائياً."
        next_line = "المطلوب منك: راجع قسم التنبيهات اليوم لو استمرت الملاحظة."
    elif sev == "info":
        status_line = "المنصة وقاعدة البيانات تعملان بشكل مستقر."
        next_line = "المطلوب منك: لا يوجد أي إجراء مطلوب منك."
    else:
        status_line = "ملاحظة خفيفة أو تحذير احترازي لا يوقف الموقع."
        next_line = "المطلوب منك: للمتابعة فقط في أقرب وقت."

    lines = [
        f"{badge}",
        f"*المنصة:* AgriPulse ({site_url})",
        f"*الوضع حالياً:* {status_line}",
        f"*السبب:* {topic}",
        f"*التفصيل المختصر:* {detail}",
        f"*{next_line}* ({now_str})",
    ]
    return "\n".join(lines)


def send_whatsapp_via_pro(
    to_number: str,
    text: str,
    cfg: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 8.0,
) -> Dict[str, Any]:
    """Authenticates and sends a plain-text WhatsApp message via the WhatsApp Pro REST API."""
    conf = cfg or resolve_whatsapp_config()
    base_url = conf.get("baseUrl") or ""
    email = conf.get("email") or ""
    password = conf.get("password") or ""
    recipient = normalize_egypt_phone(to_number or conf.get("recipient"))

    if not (base_url and email and password and recipient):
        return {"sent": False, "reason": "whatsapp_not_configured"}

    try:
        token = ""
        if (
            _cached_wa_token["url"] == base_url
            and _cached_wa_token["token"]
            and (time.time() - _cached_wa_token["fetched_at"]) < 3600
        ):
            token = _cached_wa_token["token"]

        if not token:
            login_res = requests.post(
                f"{base_url}/api/auth/login",
                json={"email": email, "password": password},
                timeout=timeout_sec,
            )
            login_data = login_res.json() if login_res.content else {}
            if login_res.status_code >= 400 or not login_data.get("token"):
                return {"sent": False, "reason": "whatsapp_auth_failed", "httpStatus": login_res.status_code}
            token = login_data["token"]
            _cached_wa_token.update({"url": base_url, "token": token, "fetched_at": time.time()})

        headers = {"Authorization": f"Bearer {token}"}
        status_res = requests.get(f"{base_url}/api/status", headers=headers, timeout=min(6.0, timeout_sec))
        if status_res.status_code == 401:
            # Re-login once on expired token
            _cached_wa_token["token"] = ""
            login_res = requests.post(
                f"{base_url}/api/auth/login",
                json={"email": email, "password": password},
                timeout=timeout_sec,
            )
            token = (login_res.json() if login_res.content else {}).get("token", "")
            if not token:
                return {"sent": False, "reason": "whatsapp_reauth_failed"}
            _cached_wa_token.update({"url": base_url, "token": token, "fetched_at": time.time()})
            headers = {"Authorization": f"Bearer {token}"}
            status_res = requests.get(f"{base_url}/api/status", headers=headers, timeout=min(6.0, timeout_sec))

        status_data = status_res.json() if status_res.content else {}
        wa_state = str(status_data.get("status") or "").lower()
        if wa_state and wa_state not in ("connected", "open", "ready"):
            return {"sent": False, "reason": f"whatsapp_device_{wa_state}", "deviceStatus": wa_state}

        send_res = requests.post(
            f"{base_url}/api/send",
            json={"to": recipient, "text": text},
            headers=headers,
            timeout=timeout_sec,
        )
        send_data = send_res.json() if send_res.content else {}
        if send_res.status_code >= 400 or send_data.get("success") is False:
            return {"sent": False, "reason": "whatsapp_send_failed", "httpStatus": send_res.status_code}
        return {"sent": True, "recipient": recipient}
    except requests.Timeout:
        return {"sent": False, "reason": "whatsapp_timeout"}
    except Exception as exc:
        logger.warning(f"WhatsApp dispatch error: {type(exc).__name__}")
        return {"sent": False, "reason": "whatsapp_network_error"}


def trigger_instant_watchdog_workflow(
    severity: str,
    source: str,
    summary: str,
    alert_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Dispatches watchdog-dispatch.yml for critical incidents, bounded by a 15-min cooldown."""
    global _last_workflow_dispatch_at
    if severity != "critical":
        return {"triggered": False, "skipped": "non_critical"}
    token = (os.getenv("GITHUB_WATCHDOG_TOKEN") or os.getenv("GH_WATCHDOG_TOKEN") or "").strip()
    if not token:
        return {"triggered": False, "skipped": "token_not_configured"}

    cooldown_sec = max(60.0, float(os.getenv("WATCHDOG_DISPATCH_COOLDOWN_SEC", "900")))
    now = time.time()
    if _last_workflow_dispatch_at and (now - _last_workflow_dispatch_at) < cooldown_sec:
        return {"triggered": False, "skipped": "cooldown"}

    repo = os.getenv("GITHUB_WATCHDOG_REPO", "AbdoLailah586/AgriPulse").strip()
    workflow_file = os.getenv("GITHUB_WATCHDOG_WORKFLOW", "watchdog-dispatch.yml").strip()
    ref = os.getenv("GITHUB_WATCHDOG_REF", "Abdo").strip()
    _last_workflow_dispatch_at = now

    try:
        res = requests.post(
            f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/dispatches",
            json={
                "ref": ref,
                "inputs": {
                    "source": str(source)[:80],
                    "severity": str(severity)[:20],
                    "summary": _strip_technical_jargon(summary, 200),
                    "alert_id": str(alert_id or "")[:64],
                },
            },
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
            timeout=6.0,
        )
        return {"triggered": res.status_code in (201, 204), "status": res.status_code}
    except Exception:
        return {"triggered": False, "skipped": "github_dispatch_error"}


def record_operational_alert(
    db_instance: Any,
    source: str,
    severity: str = "warn",
    title: str = "",
    summary_ar: str = "",
    details: Optional[Dict[str, Any]] = None,
    dedupe_key: Optional[str] = None,
    dedupe_window_seconds: int = 1800,
    notify_admin: bool = False,
    dispatch_workflow: bool = False,
) -> Dict[str, Any]:
    """
    Records an operational or security alert synchronously with L1 + L2 deduplication,
    and optionally notifies the administrator on WhatsApp Pro in plain Arabic.
    """
    sev = severity if severity in SEVERITY_LEVELS else "warn"
    effective_key = dedupe_key or f"{source}:{sev}"

    if not claim_cooldown_slot(effective_key, dedupe_window_seconds):
        return {"recorded": False, "deduped": True, "layer": "memory"}

    if not db_instance or not getattr(db_instance, "is_configured", False):
        return {"recorded": False, "reason": "db_unconfigured"}

    alert_res = db_instance.record_system_alert(
        source=source,
        severity=sev,
        title=title or source,
        summary_ar=summary_ar or title or source,
        details=details or {},
        dedupe_key=effective_key,
        dedupe_window_seconds=dedupe_window_seconds,
    )
    if not alert_res.get("inserted"):
        return {"recorded": False, "deduped": True, "layer": "database", "alertId": alert_res.get("id")}

    alert_id = alert_res.get("id")
    if notify_admin:
        try:
            custom_cfg = (db_instance.get_site_customizations(include_secrets=True) or {}).get("customConfig") or {}
        except Exception:
            custom_cfg = {}
        wa_cfg = resolve_whatsapp_config(custom_cfg)
        if wa_cfg["enabled"]:
            msg_key = f"wa:{effective_key}"
            if not db_instance.was_whatsapp_recently_sent(msg_key, hours=1):
                plain_msg = format_plain_arabic_alert(source, sev, title=title, summary_ar=summary_ar)
                send_res = send_whatsapp_via_pro(wa_cfg["recipient"], plain_msg, cfg=wa_cfg)
                db_instance.log_whatsapp_notification(
                    recipient=wa_cfg["recipient"],
                    category=source,
                    message_preview=plain_msg[:300],
                    dedupe_key=msg_key,
                    status="sent" if send_res.get("sent") else "failed",
                    error_message=send_res.get("reason", ""),
                )
                if not send_res.get("sent"):
                    db_instance.enqueue_background_job(
                        job_type="whatsapp_alert",
                        payload={"to": wa_cfg["recipient"], "text": plain_msg, "category": source},
                        dedupe_key=msg_key,
                    )

    if dispatch_workflow and sev == "critical":
        trigger_instant_watchdog_workflow(sev, source, summary_ar or title, alert_id=alert_id)

    return {"recorded": True, "alertId": alert_id}
