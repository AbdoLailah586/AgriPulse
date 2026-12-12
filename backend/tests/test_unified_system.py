"""
AgriPulse Unified End-to-End Verification Suite.
Covers ML Real-Time Engine, Stagnation Guard, RAG Assistant & Work Orders,
Agro-Hydraulic CV Correlator, Neon PostgreSQL connectivity, and FastAPI Gateway endpoints.
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.database.db import db
from backend.main import app
from cv.correlator import correlate_vision_with_hydraulics
from ml.src.realtime_engine import engine_registry
from rag.rag_engine import ask_ai_assistant_with_meta, generate_work_order


def test_ml_warmup_and_event6_degradation():
    eng = engine_registry.get_or_create("PYTEST_EVENT6")
    base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(61):
        res = eng.process_reading({
            "pump_id": "PYTEST_EVENT6",
            "timestamp": (base + timedelta(minutes=i)).isoformat(),
            "sensor_00": 1.5 + 0.02 * (i % 3),
            "sensor_04": 634.0,
            "sensor_05": 76.0 + 0.1 * (i % 2),
            "sensor_11": 48.0,
            "sensor_13": 2.0 + 0.03 * (i % 4),
            "sensor_28": 1055.0,
            "sensor_40": 55.0,
        })
    assert res["buffer_ready"] is True
    assert res["status"] == "NORMAL"
    assert res["rul_hours"] >= 400


def test_stagnation_catches_sensor13_without_false_positives():
    eng = engine_registry.get_or_create("PYTEST_STAG")
    base = datetime(2026, 1, 2, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(61):
        eng.process_reading({
            "pump_id": "PYTEST_STAG",
            "timestamp": (base + timedelta(minutes=i)).isoformat(),
            "sensor_00": 1.5 + 0.05 * (i % 3),
            "sensor_04": 634.0,
            "sensor_05": 76.0 + 0.2 * (i % 2),
            "sensor_11": 48.0,
            "sensor_13": 2.0 + 0.05 * (i % 2),
            "sensor_28": 1055.0,
            "sensor_40": 55.0,
        })
    res = eng.process_reading({
        "pump_id": "PYTEST_STAG",
        "timestamp": (base + timedelta(minutes=62)).isoformat(),
        "sensor_00": 1.5,
        "sensor_04": 634.0,
        "sensor_05": 0.0,
        "sensor_11": 48.0,
        "sensor_13": 0.0,
        "sensor_28": 1055.0,
        "sensor_40": 55.0,
    })
    flagged = {a["sensor_id"] for a in (res.get("stagnation_alerts") or [])}
    assert flagged == {"sensor_05", "sensor_13"}


def test_rag_chat_and_work_order():
    diag = {
        "pump_id": "P-04",
        "status": "CRITICAL",
        "health_index_pct": 42.0,
        "attributed_sensor": "sensor_13",
        "attribution_summary": {
            "fault_category": "MECHANICAL_COUPLING_ALIGNMENT",
            "hypothesis_title": "Coupling Misalignment",
            "fmea_reference_file": "fmea_coupling_misalignment_and_wear.md",
            "recommended_primary_action": "Inspect coupling spider insert.",
        },
    }
    chat = ask_ai_assistant_with_meta("What LOTO steps apply to P-04 coupling alignment?", diag)
    assert len(chat["response"]) > 40
    assert any("fmea_coupling_misalignment_and_wear.md" in s for s in chat["sources"])

    wo = generate_work_order(diag)
    assert wo["pump_id"] == "P-04"
    assert len(wo["loto_safety_steps"]) >= 2
    assert len(wo["inspection_checklist"]) >= 2


def test_agro_hydraulic_correlator_cases():
    # Case 2: Pump fault starvation
    c_pump = correlate_vision_with_hydraulics(
        {"task": "leaf", "primary_label": "Tomato___Early_blight"},
        {"id": "P-04", "name": "Pump P-04", "status": "CRITICAL", "metrics": {"flowRate": 320, "dischargePressure": 3.5}},
        {"soil_moisture_pct": 20.0, "air_humidity_pct": 45.0, "is_raining": False},
    )
    assert c_pump["correlation_category"] == "IRRIGATION_FAILURE_PUMP_FAULT"

    # Case 3: Biotic fungal disease while pump healthy
    c_pest = correlate_vision_with_hydraulics(
        {"task": "leaf", "primary_label": "Tomato___Late_blight"},
        {"id": "P-01", "name": "Pump P-01", "status": "HEALTHY", "metrics": {"flowRate": 480, "dischargePressure": 5.5}},
        {"soil_moisture_pct": 58.0, "air_humidity_pct": 85.0, "is_raining": False},
    )
    assert c_pest["correlation_category"] == "BIOTIC_FUNGAL_OR_PEST_INFECTION"


def test_neon_and_fastapi_gateway():
    assert db.ping() is True
    client = TestClient(app)

    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["subsystems"]["neonPostgres"] == "connected"

    p = client.get("/api/v1/pumps")
    assert p.status_code == 200
    assert isinstance(p.json()["data"], list)

    pred = client.post("/api/v1/predict?hydrate_if_cold=true", json={
        "pump_id": "PYTEST_GW",
        "mode": "industrial",
        "sensor_00": 5.84,
        "sensor_04": 618.0,
        "sensor_05": 88.5,
        "sensor_11": 52.0,
        "sensor_13": 7.80,
        "sensor_28": 980.0,
        "sensor_40": 79.2,
    })
    assert pred.status_code == 200
    pdata = pred.json()
    assert pdata["buffer_ready"] is True
    assert pdata["rul_hours"] is not None

    docs = client.get("/api/v1/assistant/documents")
    assert docs.status_code == 200
    assert len(docs.json()["data"]) >= 8

    chat = client.post("/api/v1/assistant/chat", json={"question": "Diagnose cavitation on P-04", "pumpId": "PYTEST_GW"})
    assert chat.status_code == 200
    assert len(chat.json()["response"]) > 40

    with db.connect() as conn, conn.cursor() as cur:
        for tbl in ("work_orders", "telemetry_alerts", "sensor_telemetry", "weibull_predictions", "pumps"):
            col = "id" if tbl == "pumps" else "pump_id"
            cur.execute(f"DELETE FROM {tbl} WHERE {col} = 'PYTEST_GW';")
        conn.commit()


def test_cv_crop_scan_endpoints_and_neon_persistence():
    import io
    import pandas as pd
    from PIL import Image

    client = TestClient(app)
    bench = client.get("/api/v1/crop-scan/benchmarks")
    assert bench.status_code == 200
    bdata = bench.json()["data"]
    assert bdata["leaf_model_ready"] is True
    assert bdata["ripeness_model_ready"] is True

    # Real held-out PlantVillage leaf image
    pv_test = ROOT / "cv" / "data" / "plantvillage_parquet" / "test-00000-of-00001.parquet"
    if pv_test.is_file():
        row = pd.read_parquet(pv_test).iloc[0]
        raw_item = row["image"]
        leaf_bytes = raw_item["bytes"] if isinstance(raw_item, dict) else raw_item
    else:
        buf = io.BytesIO()
        Image.new("RGB", (224, 224), color=(50, 140, 45)).save(buf, format="JPEG")
        leaf_bytes = buf.getvalue()

    leaf_resp = client.post(
        "/api/v1/crop-scan",
        files={"file": ("leaf_sample.jpg", leaf_bytes, "image/jpeg")},
        data={"task": "leaf", "pump_id": "PYTEST_CV_P4", "soil_moisture_pct": "24.0", "air_humidity_pct": "42.0"},
    )
    assert leaf_resp.status_code == 200
    leaf_json = leaf_resp.json()
    assert leaf_json["isLiveModel"] is True
    assert len(leaf_json["sample"]["detections"]) >= 1
    leaf_id = leaf_json["sample"]["id"]

    # Real fruit ripeness image via legacy 'image' multipart key to verify backwards-compatibility
    ripe_imgs = sorted((ROOT / "cv" / "fruit-vision" / "data" / "raw" / "ripeness" / "ripe").rglob("*.jpg"))
    if ripe_imgs:
        fruit_bytes = ripe_imgs[0].read_bytes()
    else:
        buf = io.BytesIO()
        Image.new("RGB", (224, 224), color=(210, 60, 30)).save(buf, format="JPEG")
        fruit_bytes = buf.getvalue()

    ripe_resp = client.post(
        "/api/v1/crop-scan",
        files={"image": ("fruit_sample.jpg", fruit_bytes, "image/jpeg")},
        data={"task": "ripeness", "pump_id": "PYTEST_CV_P1"},
    )
    assert ripe_resp.status_code == 200
    ripe_json = ripe_resp.json()
    assert ripe_json["isLiveModel"] is True
    assert ripe_json["sample"]["task"] == "ripeness"

    hist = client.get("/api/v1/crop-scan/history?limit=10")
    assert hist.status_code == 200
    ids = {row["id"] for row in hist.json()["data"]}
    assert leaf_id in ids

    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM loto_checklists WHERE work_order_id IN (SELECT id FROM work_orders WHERE pump_id IN ('PYTEST_CV_P4', 'PYTEST_CV_P1'));")
        for tbl in ("work_orders", "telemetry_alerts", "field_crop_scans", "pumps"):
            col = "associated_pump_id" if tbl == "field_crop_scans" else ("id" if tbl == "pumps" else "pump_id")
            cur.execute(f"DELETE FROM {tbl} WHERE {col} IN ('PYTEST_CV_P4', 'PYTEST_CV_P1');")
        conn.commit()


def test_hybrid_rul_endpoint_and_shared_buffer():
    client = TestClient(app)
    base = datetime(2026, 12, 5, 1, 0, 0, tzinfo=timezone.utc)
    pid = "PYTEST_RUL"
    # Hydrate PYTEST_RUL via /predict and then query /rul WITHOUT re-sending 61 warmup packets
    pred = client.post("/predict?hydrate_if_cold=true", json={
        "pump_id": pid,
        "timestamp": base.isoformat(),
        "mode": "industrial",
        "sensor_00": 5.84, "sensor_04": 618.0, "sensor_05": 88.5,
        "sensor_11": 52.0, "sensor_13": 7.80, "sensor_28": 980.0, "sensor_40": 79.2,
    })
    assert pred.status_code == 200
    assert pred.json()["buffer_ready"] is True

    rul = client.post("/rul?daily_hours=8", json={
        "pump_id": pid,
        "timestamp": (base + timedelta(minutes=1)).isoformat(),
        "mode": "industrial",
        "sensor_00": 5.95, "sensor_04": 618.0, "sensor_05": 88.8,
        "sensor_11": 52.2, "sensor_13": 7.95, "sensor_28": 975.0, "sensor_40": 80.1,
    })
    assert rul.status_code == 200
    rj = rul.json()
    assert rj["buffer_ready"] is True
    assert rj["rul_p10_conservative_hours"] <= rj["rul_p50_median_hours"] <= rj["rul_p90_optimistic_hours"]
    assert set(rj["subsystem_breakdown"].keys()) >= {"bearing_de", "thrust_bearing", "coupling", "impeller_hydraulics", "mechanical_seal", "motor_stator"}
    assert rj["bottleneck_subsystem"] in rj["subsystem_breakdown"]

    dash_rul = client.get(f"/api/v1/pumps/{pid}/rul")
    assert dash_rul.status_code == 200
    assert "subsystemBreakdown" in dash_rul.json()["data"]
    assert len(dash_rul.json()["data"]["decayCurve"]) >= 3

    with db.connect() as conn, conn.cursor() as cur:
        for tbl in ("telemetry_alerts", "sensor_telemetry", "weibull_predictions", "pumps"):
            col = "id" if tbl == "pumps" else "pump_id"
            cur.execute(f"DELETE FROM {tbl} WHERE {col} = %s;", (pid,))
        conn.commit()


def test_end_to_end_cross_subsystem_coupling():
    import io
    import pandas as pd
    from PIL import Image

    client = TestClient(app)
    pid = "PYTEST_COUPLED"
    # 1. Hardware ESP32 sends Track A + Track B telemetry packet to /telemetry/ingest
    ing = client.post("/api/v1/telemetry/ingest", json={
        "pump_id": pid,
        "mode": "industrial",
        "readings": {
            "sensor_00": 6.20, "sensor_04": 615.0, "sensor_05": 89.0,
            "sensor_11": 52.5, "sensor_13": 8.10, "sensor_28": 360.0, "sensor_40": 81.0,
            "soil_moisture_pct": 18.5, "air_temp_c": 37.2, "air_humidity_pct": 33.0, "is_raining": False,
        },
    })
    assert ing.status_code == 201
    assert "rul" in ing.json()

    # 2. CV crop scan WITHOUT explicit soil/humidity fields -> must auto-pull ESP32 Track B readings
    pv_test = ROOT / "cv" / "data" / "plantvillage_parquet" / "test-00000-of-00001.parquet"
    if pv_test.is_file():
        raw_item = pd.read_parquet(pv_test).iloc[0]["image"]
        leaf_bytes = raw_item["bytes"] if isinstance(raw_item, dict) else raw_item
    else:
        buf = io.BytesIO()
        Image.new("RGB", (224, 224), color=(110, 95, 45)).save(buf, format="JPEG")
        leaf_bytes = buf.getvalue()

    cs = client.post(
        "/api/v1/crop-scan",
        files={"file": ("leaf_coupled.jpg", leaf_bytes, "image/jpeg")},
        data={"task": "leaf", "pump_id": pid},
    )
    assert cs.status_code == 200
    cj = cs.json()
    assert cj["sample"]["usedHardwareSensors"]["soil_moisture_pct"] == 18.5
    assert cj["sample"]["linkedPumpRulHours"] is not None

    # 3. Verify /system/coupling links ML + RUL + Hardware + CV + Alerts + RAG
    coup = client.get(f"/api/v1/system/coupling?pump_id={pid}")
    assert coup.status_code == 200
    graph = coup.json()["coupling_graph"]
    assert graph["hardware_field_environment"]["soil_moisture_pct"] == 18.5
    assert graph["ml_and_rul_shared_buffer"]["latest_rul"] is not None
    assert graph["latest_cv_crop_scan"] is not None

    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM loto_checklists WHERE work_order_id IN (SELECT id FROM work_orders WHERE pump_id = %s);", (pid,))
        for tbl in ("work_orders", "telemetry_alerts", "field_crop_scans", "sensor_telemetry", "weibull_predictions", "esp32_devices", "pumps"):
            col = "associated_pump_id" if tbl == "field_crop_scans" else ("id" if tbl == "pumps" else "pump_id")
            cur.execute(f"DELETE FROM {tbl} WHERE {col} = %s;", (pid,))
        conn.commit()


def test_prototype_standby_no_false_alarms_or_93x_wear():
    from ml.src.machine_rul import rul_registry
    pid = "PYTEST_PROTO_STANDBY"
    eng = engine_registry.get_or_create(pid)
    base = datetime(2026, 2, 2, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(65):
        # Reproduce exact bench condition: pump unpowered (0A, 0 flow), transient loose contact on sensor_13 (0.05 -> 7e-7),
        # hand touch bump on sensor_00 (0.25 -> 1.1), deferred sensor_40 (0.0).
        s13 = 0.056 if i < 2 else 7.15e-7
        s00 = 1.098 if i == 63 else 0.24
        res = eng.process_reading({
            "pump_id": pid,
            "mode": "prototype",
            "timestamp": (base + timedelta(minutes=i)).isoformat(),
            "sensor_00": s00,
            "sensor_04": 2500.0,
            "sensor_05": 0.0,
            "sensor_11": 0.0,
            "sensor_13": s13,
            "sensor_28": 0.0,
            "sensor_40": 0.0,
        })
    assert res["status"] == "STANDBY"
    assert res["health_index_pct"] == 100.0
    assert res["risk_score"] == 0.0
    assert not res.get("stagnation_alerts")

    rul_out = eng.compute_hybrid_rul(reading=None, daily_hours=8.0)
    assert rul_out["active_fault_code"] == "STANDBY_IDLE"
    assert rul_out["overall_wear_acceleration_factor"] == 1.0
    assert rul_out["rul_hours"] >= 1400.0

    # Now transition to real pump running normal: prototype_baseline must NOT divide by 1e-6!
    run_res = eng.process_reading({
        "pump_id": pid,
        "mode": "prototype",
        "timestamp": (base + timedelta(minutes=65)).isoformat(),
        "sensor_00": 0.42,
        "sensor_04": 2500.0,
        "sensor_05": 1.85,
        "sensor_11": 1.85,
        "sensor_13": 0.0,
        "sensor_28": 4.2,
        "sensor_40": 0.0,
    })
    assert run_res["status"] == "NORMAL"
    run_rul = rul_registry.get_or_create(pid, mode="prototype").update({
        "pump_id": pid,
        "mode": "prototype",
        "timestamp": (base + timedelta(minutes=66)).isoformat(),
        "sensor_00": 0.42, "sensor_04": 2500.0, "sensor_05": 1.85, "sensor_11": 1.85, "sensor_13": 0.0, "sensor_28": 4.2, "sensor_40": 0.0,
    }, predict_output=run_res)
    assert run_rul["overall_wear_acceleration_factor"] <= 2.0
    assert run_rul["rul_hours"] >= 1400.0


def test_prototype_stagnation_ignores_unmounted_adxl2_and_ds18b20():
    eng = engine_registry.get_or_create("PYTEST_PROTO_UNMOUNTED")
    base = datetime(2026, 2, 1, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(62):
        res = eng.process_reading({
            "pump_id": "PYTEST_PROTO_UNMOUNTED",
            "mode": "prototype",
            "timestamp": (base + timedelta(minutes=i)).isoformat(),
            "sensor_00": 0.25 + 0.01 * (i % 3),
            "sensor_04": 2500.0,
            "sensor_05": 0.45,
            "sensor_11": 0.45,
            "sensor_13": 0.0,
            "sensor_28": 2.4,
            "sensor_40": 0.0,
        })
    flagged = {a["sensor_id"] for a in (res.get("stagnation_alerts") or [])}
    assert "sensor_13" not in flagged
    assert "sensor_40" not in flagged
    assert res["status"] != "CRITICAL"


def test_real_auth_rbac_admin_billing_cookies_and_customizations():
    import uuid
    client = TestClient(app)

    # 1. Unauthenticated access to Admin must return 401
    assert client.get("/api/v1/admin/overview").status_code == 401

    # 2. SuperAdmin real DB login
    admin_login = client.post("/api/v1/auth/login", json={
        "email": "admin@agripulse.ai",
        "password": "AgriPulseAdmin!2026",
    })
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 3. Create non-admin user via public registration and verify 403 on admin routes
    test_email = f"pytest_{uuid.uuid4().hex[:8]}@agripulse.ai"
    reg = client.post("/api/v1/auth/register", json={
        "name": "Pytest Field User",
        "email": test_email,
        "password": "Password123!",
    })
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    user_token = reg.json()["token"]
    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403

    # 4. Track anonymous cookie visitor from Google Search + page leave dwell duration
    vid = f"vid_pytest_{uuid.uuid4().hex[:8]}"
    pv = client.post("/api/v1/analytics/track", json={
        "visitor_cookie_id": vid,
        "event_type": "pageview",
        "page_path": "/operations",
        "referrer": "https://www.google.com/search?q=agripulse+iot",
        "cookie_consent": "accepted",
    })
    assert pv.status_code == 200
    sid = pv.json()["data"]["session_id"]
    assert pv.json()["data"]["referrer_source"] == "Google Search"

    lv = client.post("/api/v1/analytics/track", json={
        "visitor_cookie_id": vid,
        "session_id": sid,
        "event_type": "leave",
        "page_path": "/operations",
        "duration_seconds": 42,
    })
    assert lv.status_code == 200

    # 5. Admin inspects visitor journey, records payment, updates customization, then restores clean DB
    tl = client.get(f"/api/v1/admin/visitors/{sid}", headers=admin_headers)
    assert tl.status_code == 200
    assert tl.json()["data"]["session"]["totalDurationSec"] >= 42

    pay = client.post("/api/v1/admin/billing", headers=admin_headers, json={
        "userId": user_id,
        "planTier": "PRO",
        "amountUsd": 49.0,
        "paymentMethod": "CARD",
        "status": "PAID",
    })
    assert pay.status_code == 201

    pub = client.get("/api/v1/public/config")
    assert pub.status_code == 200
    assert "customizations" in pub.json()["data"]

    # Cleanup ONLY the synthetic test user, billing row, and visitor session cleanly
    assert client.delete(f"/api/v1/admin/users/{user_id}", headers=admin_headers).status_code == 200
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM visitor_page_events WHERE session_id::text = %s;", (sid,))
        cur.execute("DELETE FROM visitor_sessions WHERE id::text = %s;", (sid,))
        cur.execute("DELETE FROM audit_logs WHERE entity_id IN (%s, %s);", (user_id, sid))
        conn.commit()
