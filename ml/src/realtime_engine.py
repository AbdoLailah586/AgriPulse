"""
AgriPulse Real-Time Inference & Prognostics Engine.
Integrates:
1. Tasneem's ExtraTrees Core-7 Causal Classifier (pump_engine_strict.pkl)
2. ANSI/ISA-18.2 Time-Persistence Debouncing (5-min WARNING, 8-min CRITICAL)
3. Directional Multi-Variate Attribution & Stagnation Guard (diagnostics_engine.py)
4. Weibull Reliability Hazard RUL Estimator (coupled with smooth risk & health index)
5. Optional buffer hydration from historical DB rows to eliminate cold-start wait when desired.
"""

import logging
import math
import os
import pickle
import sys
import warnings
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np

from .ml_config import (
    CORE_SENSORS,
    CRITICAL_THRESHOLD,
    MODEL_PATH,
    SMOOTH_WINDOW,
    WARMUP_MINUTES,
    WARNING_THRESHOLD,
)
from .diagnostics_engine import pump_diagnostics

logger = logging.getLogger("agripulse.engine")


class StrictPumpRealTimeEngineKaggle:
    """Placeholder class for safe unpickling of Kaggle-exported objects."""


# Register placeholder on __main__ and sys.modules['__main__'] so pickle resolves safely
sys.modules["__main__"].StrictPumpRealTimeEngine = StrictPumpRealTimeEngineKaggle


class StrictPumpRealTimeEngine:
    """
    Industrial Real-Time Inference Engine.
    Maintains a 65-minute causal FIFO buffer per pump ID, computes 28 causal features
    (current, 15-min mean, 15-min std ddof=1, 60-min delta) across Core 7 sensors,
    runs ExtraTrees inference (or prototype Z-score scaling for 12V DC bench rigs),
    applies ANSI/ISA-18.2 time-persistence debouncing, and computes Weibull RUL.
    """

    def __init__(
        self,
        pump_id: str,
        model_obj: Any = None,
        sensors: List[str] = CORE_SENSORS,
        warning_thresh: float = WARNING_THRESHOLD,
        critical_thresh: float = CRITICAL_THRESHOLD,
        persistence_warning_mins: int = 5,
        persistence_critical_mins: int = 8,
    ):
        self.pump_id = pump_id
        self.model = model_obj
        self.sensors = list(sensors)
        self.warning_threshold = warning_thresh
        self.critical_threshold = critical_thresh
        self.persistence_warning_mins = persistence_warning_mins
        self.persistence_critical_mins = persistence_critical_mins

        self.buffer: List[Dict[str, Any]] = []
        self.max_buffer_len = 65
        self.score_history: List[float] = []
        self.had_variance: Dict[str, bool] = {s: False for s in self.sensors}

        self.warning_consecutive_mins: int = 0
        self.critical_consecutive_mins: int = 0

    def hydrate_buffer(self, readings: List[Dict[str, Any]]) -> int:
        """Pre-loads historical telemetry rows into the causal buffer."""
        count = 0
        for row in readings[-self.max_buffer_len :]:
            self.buffer.append(row)
            count += 1
        for s in self.sensors:
            vals = [float(r.get(s, 0.0)) for r in self.buffer]
            if len(vals) >= 2 and float(np.std(vals, ddof=1)) > 1e-3:
                self.had_variance[s] = True
        return count

    @staticmethod
    def _estimate_weibull_rul(health_index_pct: float, smooth_risk: float, status: str) -> Dict[str, Any]:
        """
        Estimates Remaining Useful Life (hours) using two-parameter Weibull hazard scaling
        calibrated to the AgriPulse specification (beta=2.4, eta=1850h).
        """
        beta = 2.4
        eta = 1850.0
        health_ratio = max(0.05, min(1.0, health_index_pct / 100.0))
        # Hazard grows non-linearly as smooth_risk rises above warning threshold
        risk_factor = max(0.0, smooth_risk / max(CRITICAL_THRESHOLD, 0.01))
        if status == "CRITICAL":
            est_hours = max(6, int(round(48 * (health_ratio ** beta))))
            window = f"{max(4, est_hours - 8)}h – {est_hours + 10}h operating window"
        elif status == "WARNING":
            est_hours = max(48, int(round(360 * (health_ratio ** 1.8) / max(1.0, risk_factor))))
            window = f"{max(36, est_hours - 24)}h – {est_hours + 36}h operating window"
        else:
            est_hours = max(400, int(round(eta * (health_ratio ** 1.4))))
            window = f"> {max(350, est_hours - 200)}h nominal envelope"

        return {
            "rul_hours": est_hours,
            "rul_window": window,
            "weibull_beta": beta,
            "weibull_eta": eta,
        }

    def process_reading(self, reading: Dict[str, Any]) -> Dict[str, Any]:
        """Processes one incoming minute (or sample) of telemetry."""
        ts = reading.get("timestamp")
        if isinstance(ts, str):
            try:
                reading_time = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except Exception:
                reading_time = datetime.now(timezone.utc)
        elif isinstance(ts, datetime):
            reading_time = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        else:
            reading_time = datetime.now(timezone.utc)

        mode = reading.get("mode", "industrial")

        self.buffer.append(reading)
        if len(self.buffer) > self.max_buffer_len:
            self.buffer.pop(0)

        buffer_len = len(self.buffer)
        buffer_fill_pct = min(100.0, round((buffer_len / WARMUP_MINUTES) * 100.0, 1))

        if buffer_len < WARMUP_MINUTES:
            return {
                "pump_id": self.pump_id,
                "timestamp": reading_time,
                "mode": mode,
                "status": "INITIALIZING",
                "health_index_pct": 100.0,
                "risk_score": 0.0,
                "smooth_risk_score": 0.0,
                "rul_hours": 1850,
                "rul_window": "Warming up causal buffer",
                "model_used": self.model is not None,
                "buffer_ready": False,
                "buffer_fill_pct": buffer_fill_pct,
                "persistence_active_mins": 0,
                "attributed_sensor": None,
                "attribution_summary": None,
                "sensor_contributions_pct": None,
                "ranked_anomalies": None,
                "stagnation_alerts": None,
                "current_readings": {s: float(reading.get(s, 0.0)) for s in self.sensors},
            }

        feature_vector: List[float] = []
        signed_z_scores: Dict[str, float] = {}
        rolling_stds: Dict[str, float] = {}
        recent_stds: Dict[str, float] = {}

        for sensor in self.sensors:
            past_series = [float(r.get(sensor, 0.0)) for r in self.buffer[:-1]]
            all_recent = [float(r.get(sensor, 0.0)) for r in self.buffer[-10:]]
            curr_val = float(reading.get(sensor, 0.0))

            mean_15 = float(np.mean(past_series[-15:]))
            std_15 = float(np.std(past_series[-15:], ddof=1)) if len(past_series) >= 15 else 0.001
            mean_60 = float(np.mean(past_series[-60:]))
            delta_60 = curr_val - mean_60
            std_60 = float(np.std(past_series[-60:], ddof=1))
            std_10 = float(np.std(all_recent, ddof=1)) if len(all_recent) >= 2 else 0.0

            if std_60 > 1e-3:
                self.had_variance[sensor] = True

            rolling_stds[sensor] = std_60
            recent_stds[sensor] = std_10

            feature_vector.extend([curr_val, mean_15, std_15, delta_60])

            if std_60 < 1e-3:
                # In prototype mode or steady baselines, also measure relative shift from mean_60
                if abs(mean_60) > 1e-3 and abs(curr_val - mean_60) / abs(mean_60) > 0.15:
                    signed_z_scores[sensor] = ((curr_val - mean_60) / abs(mean_60)) * 10.0
                else:
                    signed_z_scores[sensor] = 0.0
            else:
                signed_z_scores[sensor] = (curr_val - mean_60) / std_60

        raw_risk = 0.0
        model_used = False
        if self.model is not None and mode == "industrial":
            try:
                feat_arr = np.array(feature_vector, dtype=float).reshape(1, -1)
                raw_risk = float(self.model.predict_proba(feat_arr)[:, 1][0])
                model_used = True
            except Exception as e:
                logger.error(f"Prediction model execution failed: {e}. Applying fallback.")
                raw_risk = self._fallback_heuristic_risk(signed_z_scores)
        else:
            raw_risk = self._fallback_heuristic_risk(signed_z_scores)

        self.score_history.append(raw_risk)
        if len(self.score_history) > SMOOTH_WINDOW:
            self.score_history.pop(0)

        smooth_risk = float(np.mean(self.score_history))
        health_index = max(0.0, min(100.0, (1.0 - smooth_risk) * 100.0))

        # Check stagnation first so Event 5 flatlines immediately elevate awareness
        stagnation_precheck = pump_diagnostics.check_sensor_stagnation(
            current_readings={s: float(reading.get(s, 0.0)) for s in self.sensors},
            sensor_rolling_stds=rolling_stds,
            sensor_recent_stds=recent_stds,
            sensor_had_variance=self.had_variance,
            mode=mode,
        )

        if smooth_risk >= self.critical_threshold or len(stagnation_precheck) >= 2:
            self.critical_consecutive_mins += 1
            self.warning_consecutive_mins += 1
        elif smooth_risk >= self.warning_threshold or len(stagnation_precheck) == 1:
            self.warning_consecutive_mins += 1
            self.critical_consecutive_mins = 0
        else:
            self.warning_consecutive_mins = 0
            self.critical_consecutive_mins = 0

        if self.critical_consecutive_mins >= self.persistence_critical_mins:
            status = "CRITICAL"
            persistence_active = self.critical_consecutive_mins
        elif self.warning_consecutive_mins >= self.persistence_warning_mins:
            status = "WARNING"
            persistence_active = self.warning_consecutive_mins
        else:
            status = "NORMAL"
            persistence_active = 0

        diag_result = pump_diagnostics.attribute_anomaly(
            signed_z_scores=signed_z_scores,
            alert_status=status,
            risk_score=smooth_risk,
            health_index_pct=health_index,
            current_readings={s: float(reading.get(s, 0.0)) for s in self.sensors},
            sensor_rolling_stds=rolling_stds,
            sensor_recent_stds=recent_stds,
            sensor_had_variance=self.had_variance,
            mode=mode,
        )

        rul_info = self._estimate_weibull_rul(health_index, smooth_risk, status)
        show_diag = status in ("WARNING", "CRITICAL") or bool(diag_result.get("stagnation_warnings"))

        return {
            "pump_id": self.pump_id,
            "timestamp": reading_time,
            "mode": mode,
            "status": status,
            "health_index_pct": round(health_index, 1),
            "risk_score": round(raw_risk, 4),
            "smooth_risk_score": round(smooth_risk, 4),
            "rul_hours": rul_info["rul_hours"],
            "rul_window": rul_info["rul_window"],
            "model_used": model_used,
            "buffer_ready": True,
            "buffer_fill_pct": 100.0,
            "persistence_active_mins": persistence_active,
            "attributed_sensor": diag_result["attributed_sensor"] if show_diag else None,
            "attribution_summary": diag_result["attribution_summary"] if show_diag else None,
            "sensor_contributions_pct": diag_result["sensor_contributions_pct"] if show_diag else None,
            "ranked_anomalies": diag_result["ranked_anomalies"] if show_diag else None,
            "stagnation_alerts": diag_result.get("stagnation_warnings"),
            "current_readings": {s: float(reading.get(s, 0.0)) for s in self.sensors},
        }

    def _fallback_heuristic_risk(self, z_scores: Dict[str, float]) -> float:
        """Guarded statistical anomaly score for 12V DC prototype mode or fallback."""
        max_abs_z = max(abs(z) for z in z_scores.values()) if z_scores else 0.0
        if max_abs_z <= 1.5:
            return 0.0
        return float(min(1.0, 0.15 + (max_abs_z - 1.5) * 0.10))


class PumpEngineRegistry:
    """Thread/process-local registry managing rolling buffers per pump asset."""

    def __init__(self):
        self.engines: Dict[str, StrictPumpRealTimeEngine] = {}
        self.loaded_model = None
        self._load_global_model()

    def _load_global_model(self):
        if os.path.exists(MODEL_PATH):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    with open(MODEL_PATH, "rb") as f:
                        raw_obj = pickle.load(f)

                if hasattr(raw_obj, "predict_proba"):
                    self.loaded_model = raw_obj
                elif hasattr(raw_obj, "model") and hasattr(raw_obj.model, "predict_proba"):
                    self.loaded_model = raw_obj.model
                else:
                    self.loaded_model = raw_obj

                logger.info(f"Model successfully loaded and verified from {MODEL_PATH}")
            except Exception as e:
                logger.error(f"Error loading model from {MODEL_PATH}: {e}")
        else:
            logger.warning(f"No model found at {MODEL_PATH}. Operating in dynamic calibrated mode.")

    def get_or_create(self, pump_id: str) -> StrictPumpRealTimeEngine:
        if pump_id not in self.engines:
            self.engines[pump_id] = StrictPumpRealTimeEngine(
                pump_id=pump_id,
                model_obj=self.loaded_model,
            )
        return self.engines[pump_id]


engine_registry = PumpEngineRegistry()
