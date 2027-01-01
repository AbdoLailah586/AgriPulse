"""
AgriPulse Security Hardening, RBAC, TOTP 2FA, Upload Validation, DSAR & Watchdog Test Suite.
"""

import io
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.database.db import db, verify_password
from backend.main import app, create_access_token
from backend.monitoring import clear_monitoring_caches, record_operational_alert
from backend.security import current_totp_code, validate_uploaded_image


def setup_module():
    if db.is_configured:
        db.ensure_security_tables()


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (16, 16), color=(23, 63, 53))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_security_headers_and_strict_cors():
    client = TestClient(app)
    res = client.get(
        "/api/v1/health",
        headers={"Origin": "https://agripulse-2026.vercel.app"},
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "https://agripulse-2026.vercel.app"
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"

    evil = client.get(
        "/api/v1/health",
        headers={"Origin": "https://evil-attacker.example"},
    )
    assert evil.headers.get("access-control-allow-origin") is None


def test_password_verify_rejects_unhashed_plaintext():
    assert verify_password("SuperSecret1", "SuperSecret1") is False
    assert verify_password("", "") is False


def test_upload_validation_blocks_svg_and_allows_real_png():
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    client = TestClient(app)
    bad = client.post(
        "/api/v1/crop-scan",
        files={"file": ("exploit.svg", svg_bytes, "image/svg+xml")},
        data={"task": "leaf", "pump_id": "P-04"},
    )
    assert bad.status_code == 422

    # Direct unit test of validate_uploaded_image on genuine PNG
    validate_uploaded_image(_make_png_bytes(), "image/png", "leaf_sample.png")


def test_mutations_require_operator_or_admin_auth():
    client = TestClient(app)
    assert client.put("/api/v1/settings", json={"tempWarning": 72.0}).status_code == 401
    assert client.post("/api/v1/pumps/P-04/control", json={"action": "STOP"}).status_code == 401
    assert client.patch("/api/v1/alerts/read-all").status_code == 401
    assert client.post(
        "/api/v1/work-orders",
        json={"pumpId": "P-04", "title": "Unauthorized WO"},
    ).status_code == 401

    viewer_token = create_access_token({"id": "00000000-0000-0000-0000-000000000999", "email": "viewer@agripulse.ai", "role": "VIEWER"})
    with patch.object(db, "get_user_by_id", return_value={
        "id": "00000000-0000-0000-0000-000000000999",
        "email": "viewer@agripulse.ai",
        "role": "VIEWER",
        "tokenVersion": 1,
        "isActive": True,
        "permissions": {"adminSections": []},
    }):
        r_ctrl = client.post(
            "/api/v1/pumps/P-04/control",
            json={"action": "STOP"},
            headers={"Authorization": f"Bearer {viewer_token}"},
        )
        assert r_ctrl.status_code == 403


def test_watchdog_status_cron_secret_auth():
    client = TestClient(app)
    with patch.dict(os.environ, {"CRON_SECRET": "test-watchdog-secret-123"}):
        assert client.get("/api/v1/system/watchdog-status").status_code == 401
        assert client.get(
            "/api/store?cron=watchdog-status",
            headers={"Authorization": "Bearer wrong-secret"},
        ).status_code == 401

        if db.is_configured:
            ok = client.get(
                "/api/store?cron=watchdog-status",
                headers={"Authorization": "Bearer test-watchdog-secret-123"},
            )
        else:
            mock_snap = {
                "ok": True,
                "timestamp": "2027-01-01T00:00:00Z",
                "dbLatencyMs": 1.2,
                "openAlerts": [],
                "backgroundJobs": {"pending": 0, "retry": 0, "failed": 0},
                "hardware": {"esp32Rigs": 0, "pumpsTotal": 0},
                "security": {"activeRateLimitBlocks": 0, "openBreachReportsCount": 0},
            }
            with patch.object(type(db), "is_configured", property(lambda self: True)), patch.object(
                db, "get_watchdog_snapshot", return_value=mock_snap
            ):
                ok = client.get(
                    "/api/store?cron=watchdog-status",
                    headers={"Authorization": "Bearer test-watchdog-secret-123"},
                )
        assert ok.status_code == 200
        body = ok.json()
        assert body["ok"] is True
        assert "dbLatencyMs" in body
        assert "security" in body
        assert "backgroundJobs" in body
        assert "hardware" in body


def test_client_watchdog_ignores_hidden_tabs_and_unrealistic_lcp():
    client = TestClient(app)
    hidden = client.post("/api/v1/security/client-error", json={
        "kind": "lcp",
        "path": "/operations",
        "lcpMs": 8200,
        "isHidden": True,
    })
    assert hidden.status_code == 200
    assert hidden.json().get("ignored") == "hidden_tab"

    locked = client.post("/api/v1/security/client-error", json={
        "kind": "lcp",
        "path": "/operations",
        "lcpMs": 240000,
        "isHidden": False,
    })
    assert locked.status_code == 200
    assert locked.json().get("ignored") == "unrealistic_lcp_duration"


def test_consent_gating_blocks_unconsented_analytics():
    client = TestClient(app)
    res = client.post("/api/v1/analytics/track", json={
        "visitor_cookie_id": "vid_unconsented_test",
        "event_type": "pageview",
        "page_path": "/",
        "cookie_consent": "pending",
    })
    assert res.status_code == 200
    assert res.json()["data"]["tracked"] is False
    assert res.json()["data"]["reason"] == "consent_required"


def test_alert_dedupe_and_stale_job_skip():
    clear_monitoring_caches()
    dedupe_key = f"pytest-dedupe:{uuid.uuid4().hex[:8]}"
    first = record_operational_alert(
        db,
        source="client.error",
        severity="warn",
        title="Pytest Dedupe Alert",
        summary_ar="اختبار منع تكرار التنبيهات.",
        dedupe_key=dedupe_key,
        dedupe_window_seconds=3600,
        notify_admin=False,
    )
    second = record_operational_alert(
        db,
        source="client.error",
        severity="warn",
        title="Pytest Dedupe Alert",
        summary_ar="اختبار منع تكرار التنبيهات.",
        dedupe_key=dedupe_key,
        dedupe_window_seconds=3600,
        notify_admin=False,
    )
    assert first.get("recorded") is True
    assert second.get("deduped") is True

    # Verify stale >2h WhatsApp job is automatically skipped
    stale_job_id = db.enqueue_background_job(
        "whatsapp_alert",
        {"to": "201000000000", "text": "stale alert"},
        dedupe_key=f"wa-stale:{uuid.uuid4().hex[:8]}",
    )
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE background_jobs SET created_at = %s WHERE id::text = %s;",
            (datetime.now(timezone.utc) - timedelta(hours=3), stale_job_id),
        )
        conn.commit()
    job_summary = db.process_background_jobs(lambda to, txt: {"sent": True})
    assert job_summary["skippedStale"] >= 1

    # Cleanup synthetic alert and job row
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM system_alerts WHERE dedupe_key = %s;", (dedupe_key,))
        cur.execute("DELETE FROM background_jobs WHERE id::text = %s;", (stale_job_id,))
        conn.commit()


def test_totp_2fa_owner_protection_logout_all_dsar_and_breach():
    client = TestClient(app)
    email = f"sec_{uuid.uuid4().hex[:8]}@agripulse.ai"
    reg = client.post("/api/v1/auth/register", json={
        "name": "Security User",
        "email": email,
        "password": "Password123!",
        "consentAnalytics": True,
        "birthConfirmed": True,
    })
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    token = reg.json()["token"]
    u_headers = {"Authorization": f"Bearer {token}"}

    # Setup & confirm TOTP 2FA
    setup = client.post("/api/v1/auth/totp/setup", headers=u_headers)
    assert setup.status_code == 200
    secret = setup.json()["data"]["secret"]
    code = current_totp_code(secret)

    confirm = client.post("/api/v1/auth/totp/confirm", headers=u_headers, json={"code": code})
    assert confirm.status_code == 200

    # Next password login requires TOTP challenge
    step1 = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert step1.status_code == 200
    assert step1.json()["requiresTotp"] is True
    challenge = step1.json()["challengeToken"]

    step2 = client.post("/api/v1/auth/totp/verify-login", json={
        "code": current_totp_code(secret),
        "challengeToken": challenge,
    })
    assert step2.status_code == 200
    assert "token" in step2.json()

    # Logout all devices bumps token_version and invalidates old token
    lo = client.post("/api/v1/auth/logout-all", headers=u_headers)
    assert lo.status_code == 200
    assert client.get("/api/v1/auth/profile", headers=u_headers).status_code == 401

    # Fresh login works and DSAR export returns profile
    fresh_headers = {"Authorization": f"Bearer {step2.json()['token']}"}
    # Step2 token also had old tv before logout-all, so re-verify fresh login after logout-all:
    relogin1 = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    relogin2 = client.post("/api/v1/auth/totp/verify-login", json={
        "code": current_totp_code(secret),
        "challengeToken": relogin1.json()["challengeToken"],
    })
    fresh_headers = {"Authorization": f"Bearer {relogin2.json()['token']}"}

    dsar = client.get("/api/v1/auth/my-data", headers=fresh_headers)
    assert dsar.status_code == 200
    assert dsar.json()["data"]["profile"]["email"] == email

    # Breach report 48h box
    with patch("backend.monitoring.send_whatsapp_via_pro", return_value={"sent": False, "reason": "mocked"}):
        br = client.post("/api/v1/security/breach-report", json={
            "reporterEmail": email,
            "reporterName": "Security User",
            "category": "suspected_leak",
            "description": "Synthetic automated test breach verification payload.",
        })
        assert br.status_code == 201
        breach_id = br.json()["data"]["id"]

    # Owner protection: admin cannot demote primary owner admin@agripulse.ai
    admin_login = client.post("/api/v1/auth/login", json={
        "email": "admin@agripulse.ai",
        "password": "AgriPulseAdmin!2026",
    })
    assert admin_login.status_code == 200
    a_headers = {"Authorization": f"Bearer {admin_login.json()['token']}"}
    owner_id = admin_login.json()["user"]["id"]

    demote_owner = client.put(f"/api/v1/admin/users/{owner_id}", headers=a_headers, json={"role": "VIEWER"})
    assert demote_owner.status_code == 403

    # Self-service DSAR deletion + breach cleanup
    dsar_del = client.delete("/api/v1/auth/my-data", headers=fresh_headers)
    assert dsar_del.status_code == 200
    assert dsar_del.json()["deleted"] is True

    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM system_alerts WHERE dedupe_key = %s;", (f"breach:{breach_id}",))
        cur.execute("DELETE FROM data_breach_reports WHERE id::text = %s;", (breach_id,))
        cur.execute("DELETE FROM whatsapp_notifications WHERE category = 'security.breachReport';")
        cur.execute("DELETE FROM audit_logs WHERE entity_id = %s;", (user_id,))
        conn.commit()
