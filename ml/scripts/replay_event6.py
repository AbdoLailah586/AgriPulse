"""
AgriPulse Event 6 Live Replay & Demonstration Script.
Simulates a live telemetry stream leading into Event 6 (Mechanical Coupling Failure).
"""

import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.src.realtime_engine import engine_registry


def run_event6_simulation(delay_sec: float = 0.0):
    print("=" * 78)
    print("  AGRIPULSE PREDICTIVE MAINTENANCE — EVENT 6 REPLAY SIMULATION")
    print("=" * 78)

    engine = engine_registry.get_or_create("DEMO_PUMP_001")
    base_time = datetime(2018, 7, 6, 8, 0, 0, tzinfo=timezone.utc)

    for m in range(61):
        ts = base_time + timedelta(minutes=m)
        res = engine.process_reading({
            "pump_id": "DEMO_PUMP_001",
            "timestamp": ts.isoformat(),
            "sensor_00": 1.48 + 0.02 * (m % 3),
            "sensor_04": 634.0,
            "sensor_05": 76.2 + 0.1 * (m % 2),
            "sensor_11": 48.1,
            "sensor_13": 1.95 + 0.03 * (m % 4),
            "sensor_28": 1055.0,
            "sensor_40": 54.5 + 0.05 * (m % 5),
        })
    print(f"Buffer Ready: {res['buffer_ready']} | Status: {res['status']} | Health: {res['health_index_pct']}%")

    for m in range(61, 72):
        ts = base_time + timedelta(minutes=m)
        res = engine.process_reading({
            "pump_id": "DEMO_PUMP_001",
            "timestamp": ts.isoformat(),
            "sensor_00": 1.50,
            "sensor_04": 634.0,
            "sensor_05": 76.0,
            "sensor_11": 48.0,
            "sensor_13": 2.00,
            "sensor_28": 1055.0,
            "sensor_40": 55.0,
        })

    warning_announced = False
    critical_announced = False
    for m in range(72, 131):
        ts = base_time + timedelta(minutes=m)
        progress = min(1.0, (m - 72) / 45.0)
        res = engine.process_reading({
            "pump_id": "DEMO_PUMP_001",
            "timestamp": ts.isoformat(),
            "sensor_00": 1.50 + 1.90 * (progress ** 1.1),
            "sensor_04": 634.0 - 12.0 * progress,
            "sensor_05": 76.0 + 4.5 * progress,
            "sensor_11": 48.0 + 3.0 * progress,
            "sensor_13": 2.00 + 7.50 * (progress ** 1.2),
            "sensor_28": 1055.0 - 10.0 * progress,
            "sensor_40": 55.0 + 15.0 * progress,
        })
        if res["status"] == "WARNING" and not warning_announced:
            print(f"[WARNING] Min {m} | Risk={res['smooth_risk_score']:.4f} | RUL={res['rul_hours']}h | Sensor={res['attributed_sensor']}")
            warning_announced = True
        if res["status"] == "CRITICAL" and not critical_announced:
            print(f"[CRITICAL] Min {m} | Risk={res['smooth_risk_score']:.4f} | RUL={res['rul_hours']}h | Sensor={res['attributed_sensor']}")
            critical_announced = True
        if delay_sec > 0:
            time.sleep(delay_sec)

    assert warning_announced or critical_announced, "Event 6 degradation should trigger warning/critical"
    print("SIMULATION COMPLETE.")


if __name__ == "__main__":
    run_event6_simulation()
