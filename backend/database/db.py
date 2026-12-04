"""
AgriPulse Neon PostgreSQL Database Persistence Layer.
Connects FastAPI Unified Gateway to Neon Serverless PostgreSQL (`neondb`)
using psycopg 3 with clean schema initialization, seed loading, and
graceful in-memory fallback if DATABASE_URL is unset or temporarily offline.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

logger = logging.getLogger("agripulse.db")

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parents[1]
load_dotenv(ROOT_DIR / ".env", override=False)
SCHEMA_PATH = BASE_DIR / "schema.sql"
SEED_PATH = BASE_DIR / "seed_data.sql"


def get_database_url() -> Optional[str]:
    url = os.getenv("DATABASE_URL")
    return url.strip() if url and url.strip() else None


class NeonDatabase:
    """Synchronous psycopg3 repository helper with automatic fallback awareness."""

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
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=10)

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
        """Executes schema.sql and seed_data.sql idempotently on Neon PostgreSQL."""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        seed_sql = SEED_PATH.read_text(encoding="utf-8")
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
                cur.execute(seed_sql)
            conn.commit()
        return self.sync_initial_operational_data()

    def sync_initial_operational_data(self) -> Dict[str, Any]:
        """Ensures sensor_telemetry, weibull_predictions, and rag_documents have baseline rows."""
        fmea_dir = BASE_DIR.parent.parent / "rag" / "kb" / "fmea"
        counts: Dict[str, int] = {}
        with self.connect() as conn:
            with conn.cursor() as cur:
                # 1. Seed initial telemetry rows per pump if sensor_telemetry is empty
                cur.execute("SELECT COUNT(*) AS cnt FROM sensor_telemetry;")
                if cur.fetchone()["cnt"] == 0:
                    cur.execute("SELECT id, current_status FROM pumps;")
                    pumps = cur.fetchall()
                    for p in pumps:
                        pid = p["id"]
                        st = p["current_status"]
                        vib = 5.84 if st == "CRITICAL" else (4.62 if st == "WARNING" else 1.82)
                        temp = 79.2 if st == "CRITICAL" else (67.8 if st == "WARNING" else 48.5)
                        flow = 382.0 if st == "CRITICAL" else (410.0 if st == "WARNING" else 450.0)
                        press = 6.85 if st == "CRITICAL" else (4.85 if st == "WARNING" else 5.20)
                        curr = 31.4 if st == "CRITICAL" else (22.4 if st == "WARNING" else 18.2)
                        for idx, mult in enumerate([0.82, 0.88, 0.93, 0.97, 1.0]):
                            cur.execute(
                                """
                                INSERT INTO sensor_telemetry (
                                    pump_id, recorded_at,
                                    vibration_rms_x, vibration_rms_y, vibration_rms_z, vibration_rms_max, vibration_peak_g,
                                    bearing_temp_c, motor_casing_temp_c, suction_pressure_bar, discharge_pressure_bar,
                                    flow_rate_lpm, current_amp, voltage_volts, active_power_kw, frequency_hz, cavitation_index,
                                    fft_spectrum_json
                                ) VALUES (
                                    %s, NOW() - (%s || ' hours')::interval,
                                    %s, %s, %s, %s, %s,
                                    %s, %s, %s, %s,
                                    %s, %s, %s, %s, %s, %s,
                                    %s::jsonb
                                )
                                """,
                                (
                                    pid,
                                    (4 - idx) * 4,
                                    round(vib * mult * 0.9, 3),
                                    round(vib * mult * 0.95, 3),
                                    round(vib * mult, 3),
                                    round(vib * mult, 3),
                                    round(vib * mult * 1.4, 3),
                                    round(temp - (4 - idx) * 1.5, 2),
                                    round(temp - (4 - idx) * 1.2, 2),
                                    1.12 if st == "CRITICAL" else 1.45,
                                    round(press, 3),
                                    round(flow, 2),
                                    round(curr, 2),
                                    380.0,
                                    round(curr * 0.58, 2),
                                    54.2 if st == "CRITICAL" else 50.0,
                                    0.72 if st == "CRITICAL" else 0.12,
                                    json.dumps({"sensor_00": round(vib * mult, 2), "sensor_40": round(temp, 1)}),
                                ),
                            )

                # 2. Seed initial Weibull predictions if empty
                cur.execute("SELECT COUNT(*) AS cnt FROM weibull_predictions;")
                if cur.fetchone()["cnt"] == 0:
                    cur.execute("SELECT id, current_rul_hours, current_failure_mode, current_status FROM pumps;")
                    for p in cur.fetchall():
                        rul = int(p["current_rul_hours"] or 1850)
                        prob24 = 0.88 if p["current_status"] == "CRITICAL" else (0.31 if p["current_status"] == "WARNING" else 0.02)
                        prob7d = 0.96 if p["current_status"] == "CRITICAL" else (0.64 if p["current_status"] == "WARNING" else 0.06)
                        cur.execute(
                            """
                            INSERT INTO weibull_predictions (
                                pump_id, rul_estimated_hours, rul_lower_bound_hours, rul_upper_bound_hours,
                                shape_parameter_beta, scale_parameter_eta, failure_probability_24h, failure_probability_7d,
                                diagnosed_fault, top_shap_features
                            ) VALUES (%s, %s, %s, %s, 2.400, 1850.00, %s, %s, %s, %s::jsonb)
                            """,
                            (
                                p["id"],
                                rul,
                                max(4, int(rul * 0.85)),
                                int(rul * 1.15),
                                prob24,
                                prob7d,
                                p["current_failure_mode"] or "Nominal",
                                json.dumps({"sensor_00": 0.42, "sensor_13": 0.31, "sensor_40": 0.27}),
                            ),
                        )

                # 3. Sync FMEA docs into rag_documents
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

                for tbl in ["pumps", "irrigation_sectors", "sensor_telemetry", "telemetry_alerts", "work_orders", "rag_documents", "field_crop_scans"]:
                    cur.execute(f"SELECT COUNT(*) AS cnt FROM {tbl};")
                    counts[tbl] = cur.fetchone()["cnt"]
            conn.commit()
        return counts

    # ------------------------------------------------------------------
    # Query & Persistence Methods matching Frontend API Contracts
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
                "pumpsCount": int(r["pumps_count"] or 6),
                "nominalPressure": float(r["nominal_pressure_bar"]),
                "nominalFlow": float(r["nominal_flow_lpm"]),
            }
            for r in rows
        ]

    def get_pumps(self, sector_id: Optional[str] = None, status: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        sql = """
            SELECT p.*,
                t.vibration_rms_max, t.bearing_temp_c, t.discharge_pressure_bar,
                t.suction_pressure_bar, t.current_amp, t.flow_rate_lpm,
                t.frequency_hz, t.active_power_kw,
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

            vib = float(r["vibration_rms_max"] or (5.84 if r["current_status"] == "CRITICAL" else 1.82))
            temp = float(r["bearing_temp_c"] or (79.2 if r["current_status"] == "CRITICAL" else 48.5))
            press = float(r["discharge_pressure_bar"] or 5.20)
            suct = float(r["suction_pressure_bar"] or 1.45)
            curr = float(r["current_amp"] or 18.2)
            flow = float(r["flow_rate_lpm"] or float(r["rated_flow_lpm"]))
            freq = float(r["frequency_hz"] or 50.0)
            pwr = float(r["active_power_kw"] or 15.0)
            eff = round(min(92.0, max(58.0, 88.0 - max(0.0, vib - 1.5) * 4.2)), 1)

            out.append({
                "id": r["id"],
                "name": r["name"],
                "sectorId": r["sector_id"],
                "model": r["model"],
                "serial": r["serial_number"],
                "status": r["current_status"],
                "healthScore": int(r["current_health_score"] or 90),
                "rulHours": int(r["current_rul_hours"] or 1420),
                "rulWindow": r["current_rul_window"] or "Nominal operating window",
                "failureMode": r["current_failure_mode"] or "Nominal Operation",
                "urgency": r["urgency_level"] or "NORMAL",
                "lastSync": r["last_sync_at"].isoformat() if r["last_sync_at"] else "Just now",
                "metrics": {
                    "vibrationRms": round(vib, 2),
                    "casingTemp": round(temp, 1),
                    "dischargePressure": round(press, 2),
                    "suctionPressure": round(suct, 2),
                    "motorCurrent": round(curr, 1),
                    "flowRate": round(flow, 1),
                    "frequencyHz": round(freq, 1),
                    "powerKw": round(pwr, 1),
                    "efficiencyPercent": eff,
                },
                "thresholds": {
                    "vibrationWarning": float(r["vibration_warning_mm_s"] or 4.5),
                    "vibrationCritical": float(r["vibration_critical_mm_s"] or 7.1),
                    "tempWarning": float(r["temp_warning_c"] or 75.0),
                    "tempCritical": float(r["temp_critical_c"] or 88.0),
                    "pressureMax": 7.5,
                    "currentMax": 30.0,
                },
                "installationDate": str(r["commissioning_date"]),
                "cumulativeRuntimeHours": 6420 if r["id"] == "P-04" else 3850,
                "technicianNotes": r["current_failure_mode"] or "Operating within nominal ISO 10816 envelope.",
            })
        return out

    def get_pump_telemetry(self, pump_id: str, limit: int = 24) -> List[Dict[str, Any]]:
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
                "time": r["recorded_at"].strftime("%H:%M") if r["recorded_at"] else "00:00",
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
                "sensor_04": float(raw.get("sensor_04", 634.0)),
                "sensor_05": float(raw.get("sensor_05", r["current_amp"])),
                "sensor_11": float(raw.get("sensor_11", r["current_amp"])),
                "sensor_13": float(raw.get("sensor_13", r["vibration_rms_max"])),
                "sensor_28": float(raw.get("sensor_28", r["flow_rate_lpm"])),
                "sensor_40": float(raw.get("sensor_40", r["bearing_temp_c"])),
                "sensor_48": float(raw.get("sensor_48", r["discharge_pressure_bar"])),
            })
        return buffer_rows

    def record_telemetry_and_prediction(
        self,
        pump_id: str,
        readings: Dict[str, Any],
        pred: Optional[Dict[str, Any]] = None,
    ) -> None:
        vib = float(readings.get("sensor_00", 1.5))
        temp = float(readings.get("sensor_40", 48.0))
        curr = float(readings.get("sensor_05", 18.0))
        flow = float(readings.get("sensor_28", 400.0))
        press = float(readings.get("sensor_48") or 5.2)

        with self.connect() as conn, conn.cursor() as cur:
            # Ensure pump row exists so FK never fails for prototype/test pumps
            cur.execute("SELECT 1 FROM pumps WHERE id = %s;", (pump_id,))
            if not cur.fetchone():
                cur.execute(
                    """
                    INSERT INTO pumps (
                        id, name, sector_id, model, serial_number, rated_power_kw, rated_speed_rpm,
                        rated_flow_lpm, rated_head_meters, commissioning_date, current_status, current_health_score
                    ) VALUES (
                        %s, %s, 'sector-delta-7', 'ESP32 Benchtop / Field Rig', %s, 15.0, 2900, 450.0, 45.0, CURRENT_DATE, 'HEALTHY', 100
                    ) ON CONFLICT (id) DO NOTHING;
                    """,
                    (pump_id, f"Pump {pump_id} (Edge Gateway)", f"SN-{pump_id}"),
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
                    round(temp, 2), round(temp, 2), 1.2, round(press, 3),
                    round(flow, 2), round(curr, 2), 380.0, round(curr * 0.58, 2), 50.0, 0.25 if vib < 4.5 else 0.78,
                    json.dumps(readings, default=str),
                ),
            )

            if pred:
                st = pred.get("status", "NORMAL")
                mapped_status = "HEALTHY" if st in ("NORMAL", "INITIALIZING") else st
                health = int(round(float(pred.get("health_index_pct", 100.0))))
                rul = int(pred.get("rul_hours") or 1850)
                summary = pred.get("attribution_summary") or {}
                failure_mode = summary.get("hypothesis_title") or "Nominal Operation"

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
                "timestamp": r["created_at"].isoformat() if r["created_at"] else "Just now",
                "title": r["title"],
                "finding": r["description"],
                "prescribedAction": f"Value {float(r['triggered_value']):.2f} {r['unit']} breached limit {float(r['threshold_limit']):.2f} {r['unit']}.",
                "technicianDispatched": "Tariq Mansour",
                "eta": "30 Mins" if r["severity"] == "CRITICAL" else "2 Hours",
            })

        unread = sum(1 for a in alerts if a["status"] == "UNREAD")
        return {"alerts": alerts, "total": len(alerts), "unreadCount": unread}

    def create_alert(self, pump_id: str, severity: str, title: str, description: str, value: float, limit: float, unit: str) -> str:
        alert_id = f"ALT-{int(datetime.now(timezone.utc).timestamp()) % 100000}"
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
                "assignedTechnician": r["assignee_name"] or "Tariq Mansour",
                "estimatedDowntimeHours": float(r["estimated_hours"] or 2.0),
                "targetCompletion": r["due_date"].strftime("%Y-%m-%d %H:%M") if r["due_date"] else "Within 48h",
                "spareParts": ["SKF Bearing Kit", "Mechanical Seal Kit"],
                "safetyRequirements": " | ".join(loto_steps[:2]) if loto_steps else "Standard LOTO Protocol on Main MCC Breaker",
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
        loto_steps = payload.get("lotoSteps") or [payload.get("safetyRequirements") or "Isolate MCC breaker and apply LOTO padlock."]

        with self.connect() as conn, conn.cursor() as cur:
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
            "assignedTechnician": payload.get("assignedTechnician", "Tariq Mansour"),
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
                set_clauses.append(f"{col_map[k]} = %s")
                params.append(v)
        if set_clauses:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute(f"UPDATE system_thresholds SET {', '.join(set_clauses)}, updated_at = NOW() WHERE id = 1;", params)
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
                INSERT INTO field_crop_scans (
                    id, sector_id, associated_pump_id, image_url, primary_diagnosis,
                    confidence_score, severity_level, water_stress_correlation, detections_json
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (id) DO NOTHING;
                """,
                (
                    scan_id,
                    sector_id,
                    pump_id,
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


db = NeonDatabase()
