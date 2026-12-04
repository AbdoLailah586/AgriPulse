"""
AgriPulse End-to-End Adversarial Stress Test & Operational Resilience Audit.
"""

import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.src.realtime_engine import engine_registry


def run_stress_test():
    print("=" * 80)
    print("   AGRIPULSE ADVERSARIAL STRESS TEST & OPERATIONAL RESILIENCE AUDIT")
    print("=" * 80)

    base_t = datetime(2024, 5, 1, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Transient Noise Suppression
    engine1 = engine_registry.get_or_create("STRESS_PUMP_SPIKE")
    for i in range(61):
        engine1.process_reading({
            "pump_id": "STRESS_PUMP_SPIKE",
            "timestamp": (base_t + timedelta(minutes=i)).isoformat(),
            "sensor_00": 1.5, "sensor_04": 634.0, "sensor_05": 76.0, "sensor_11": 48.0,
            "sensor_13": 2.0, "sensor_28": 1055.0, "sensor_40": 55.0,
        })
    spike_times = [65, 75, 85]
    spikes_suppressed = 0
    for m in range(62, 95):
        reading = {
            "pump_id": "STRESS_PUMP_SPIKE",
            "timestamp": (base_t + timedelta(minutes=m)).isoformat(),
            "sensor_00": 1.5, "sensor_04": 634.0, "sensor_05": 76.0, "sensor_11": 48.0,
            "sensor_13": 2.0, "sensor_28": 1055.0, "sensor_40": 55.0,
        }
        if any(st <= m <= st + 1 for st in spike_times):
            reading.update({"sensor_13": 9.8, "sensor_00": 4.5, "sensor_05": 95.0})
        res = engine1.process_reading(reading)
        if any(m == st + 1 for st in spike_times) and res["status"] == "NORMAL":
            spikes_suppressed += 1
    print(f"[TEST 1] Spike Debouncing: {spikes_suppressed}/{len(spike_times)} suppressed.")
    assert spikes_suppressed == len(spike_times)

    # 2. Sensor Decoupling (Event 5) - verifies BOTH sensor_05 and sensor_13 caught without false positives
    engine2 = engine_registry.get_or_create("STRESS_PUMP_FLATLINE")
    for i in range(61):
        engine2.process_reading({
            "pump_id": "STRESS_PUMP_FLATLINE",
            "timestamp": (base_t + timedelta(minutes=i)).isoformat(),
            "sensor_00": 1.5 + 0.05 * (i % 3), "sensor_04": 634.0, "sensor_05": 76.0 + 0.2 * (i % 2),
            "sensor_11": 48.0, "sensor_13": 2.0 + 0.05 * (i % 2), "sensor_28": 1055.0, "sensor_40": 55.0,
        })
    res2 = engine2.process_reading({
        "pump_id": "STRESS_PUMP_FLATLINE",
        "timestamp": (base_t + timedelta(minutes=62)).isoformat(),
        "sensor_00": 0.4, "sensor_04": 634.0, "sensor_05": 0.0,
        "sensor_11": 48.0, "sensor_13": 0.0, "sensor_28": 1055.0, "sensor_40": 55.0,
    })
    flagged = [a["sensor_id"] for a in (res2.get("stagnation_alerts") or [])]
    print(f"[TEST 2] Sensor Decoupling flagged: {flagged}")
    assert set(flagged) == {"sensor_05", "sensor_13"}, f"Unexpected flagged sensors: {flagged}"

    # 3. 12V DC Prototype Mode Adaptation
    engine3 = engine_registry.get_or_create("STRESS_PUMP_PROTO")
    for i in range(61):
        engine3.process_reading({
            "pump_id": "STRESS_PUMP_PROTO",
            "timestamp": (base_t + timedelta(minutes=i)).isoformat(),
            "mode": "prototype",
            "sensor_00": 0.25 + 0.01 * (i % 3), "sensor_04": 2500.0, "sensor_05": 2.2 + 0.05 * (i % 2),
            "sensor_11": 2.2, "sensor_13": 0.15 + 0.01 * (i % 2), "sensor_28": 5.2, "sensor_40": 32.0,
        })
    proto_status = "NORMAL"
    for m in range(62, 75):
        res3 = engine3.process_reading({
            "pump_id": "STRESS_PUMP_PROTO",
            "timestamp": (base_t + timedelta(minutes=m)).isoformat(),
            "mode": "prototype",
            "sensor_00": 0.85, "sensor_04": 2300.0, "sensor_05": 3.8,
            "sensor_11": 3.8, "sensor_13": 0.80, "sensor_28": 1.5, "sensor_40": 38.0,
        })
        if res3["status"] in ("WARNING", "CRITICAL"):
            proto_status = res3["status"]
    print(f"[TEST 3] Prototype Mode escalated to: {proto_status}")
    assert proto_status in ("WARNING", "CRITICAL")

    # 4. Throughput Benchmark
    t0 = time.perf_counter()
    for p_id in range(10):
        eng = engine_registry.get_or_create(f"FIELD_PUMP_{p_id:02d}")
        for m in range(65):
            eng.process_reading({
                "pump_id": f"FIELD_PUMP_{p_id:02d}",
                "timestamp": (base_t + timedelta(minutes=m)).isoformat(),
                "sensor_00": 1.5 + 0.1 * p_id, "sensor_04": 634.0, "sensor_05": 76.0,
                "sensor_11": 48.0, "sensor_13": 2.0, "sensor_28": 1055.0, "sensor_40": 55.0,
            })
    dt = time.perf_counter() - t0
    print(f"[TEST 4] 650 inferences in {dt:.2f}s ({(dt / 650) * 1000:.2f} ms/req)")
    print("ALL STRESS TESTS PASSED.")


if __name__ == "__main__":
    run_stress_test()
