"""Configuration loader for AgriPulse real-time pump predictive maintenance engine."""

import json
import os
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent.parent
STRICT_MODEL_DIR = ML_DIR / "models" / "strict"

CONFIG_PATH = os.getenv("CONFIG_PATH", str(STRICT_MODEL_DIR / "model_config.json"))
MODEL_PATH = os.getenv("MODEL_PATH", str(STRICT_MODEL_DIR / "pump_engine_strict.pkl"))

if os.path.exists(CONFIG_PATH):
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        MODEL_CONFIG = json.load(f)
else:
    MODEL_CONFIG = {
        "calibrated_thresholds": {
            "warning_threshold": 0.3017,
            "critical_threshold": 0.3691,
        },
        "sensor_configuration": {
            "sensors_list": [
                "sensor_00",
                "sensor_04",
                "sensor_05",
                "sensor_11",
                "sensor_13",
                "sensor_28",
                "sensor_40",
            ]
        },
    }

_cal_thresh = MODEL_CONFIG.get("calibrated_thresholds", {})
_sensor_cfg = MODEL_CONFIG.get("sensor_configuration", {})

WARNING_THRESHOLD = float(os.getenv("WARNING_THRESHOLD", _cal_thresh.get("warning_threshold", 0.3017)))
CRITICAL_THRESHOLD = float(os.getenv("CRITICAL_THRESHOLD", _cal_thresh.get("critical_threshold", 0.3691)))

CORE_SENSORS = _sensor_cfg.get(
    "sensors_list",
    ["sensor_00", "sensor_04", "sensor_05", "sensor_11", "sensor_13", "sensor_28", "sensor_40"],
)
WARMUP_MINUTES = int(_sensor_cfg.get("buffer_warmup_minutes", 61))
SMOOTH_WINDOW = int(_sensor_cfg.get("smoothing_window_minutes", 15))
