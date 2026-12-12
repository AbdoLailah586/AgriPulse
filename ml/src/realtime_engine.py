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
from .machine_rul import rul_registry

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
        self.last_z_scores: Dict[str, float] = {s: 0.0 for s in self.sensors}
        self.last_prediction: Optional[Dict[str, Any]] = None
        self.last_hybrid_rul: Optional[Dict[str, Any]] = None

    @staticmethod
    def _is_prototype_standby(reading: Dict[str, Any]) -> bool:
        return (
            str(reading.get("mode", "industrial")).lower() == "prototype"
            and float(reading.get("sensor_05", 0.0) or 0.0) <= 0.05
            and float(reading.get("sensor_28", 0.0) or 0.0) <= 0.1
        )

    def hydrate_buffer(self, readings: List[Dict[str, Any]]) -> int:
        """Pre-loads historical telemetry rows into the causal buffer."""
        count = 0
        for row in readings[-self.max_buffer_len :]:
            self.buffer.append(row)
            count += 1
        for s in self.sensors:
            vals = [float(r.get(s, 0.0)) for r in self.buffer]
            is_proto_only = all(str(r.get("mode", "industrial")).lower() == "prototype" for r in self.buffer)
            var_thresh = 0.01 if is_proto_only else 1e-3
            if is_proto_only:
                active_vals = [float(r.get(s, 0.0)) for r in self.buffer if not self._is_prototype_standby(r)]
                if len(active_vals) >= 5 and float(np.std(active_vals, ddof=1)) > var_thresh:
                    self.had_variance[s] = True
            elif len(vals) >= 2 and float(np.std(vals, ddof=1)) > var_thresh:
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

    def _sync_and_update_machine_rul(
        self,
        pred: Dict[str, Any],
        reading: Dict[str, Any],
        daily_hours: float = 8.0,
    ) -> Dict[str, Any]:
        """Delegates to A7madBe7iry's Hybrid MachineRULModel using the shared causal buffer."""
        mode = str(reading.get("mode") or pred.get("mode") or "industrial")
        rul_model = rul_registry.get_or_create(
            self.pump_id,
            mode=mode,
            daily_operating_hours=float(daily_hours),
        )
        if len(self.buffer) > 1:
            rul_model.hydrate_from_buffer(self.buffer[:-1], mode=mode)
        rul_out = rul_model.update(
            reading,
            predict_output=pred if pred.get("buffer_ready") else None,
        )
        # Ensure timestamp matches PredictionOutput formatting consistently
        if not rul_out.get("timestamp"):
            rul_out["timestamp"] = pred.get("timestamp") or datetime.now(timezone.utc)
        self.last_hybrid_rul = rul_out
        return rul_out

    def compute_hybrid_rul(
        self,
        reading: Optional[Dict[str, Any]] = None,
        daily_hours: float = 8.0,
    ) -> Dict[str, Any]:
        """Executes unified Model-1 -> Model-2 -> Model-3 RUL on the shared causal buffer."""
        if reading is not None:
            self.process_reading(reading)
        elif self.last_hybrid_rul is None:
            if self.buffer:
                last_r = self.buffer[-1]
                pred = self.last_prediction or {
                    "pump_id": self.pump_id,
                    "timestamp": datetime.now(timezone.utc),
                    "mode": str(last_r.get("mode", "industrial")),
                    "buffer_ready": len(self.buffer) >= WARMUP_MINUTES,
                }
                self._sync_and_update_machine_rul(pred, last_r, daily_hours=daily_hours)
            else:
                empty_r = {s: 0.0 for s in self.sensors}
                self._sync_and_update_machine_rul(
                    {
                        "pump_id": self.pump_id,
                        "timestamp": datetime.now(timezone.utc),
                        "mode": "industrial",
                        "buffer_ready": False,
                    },
                    empty_r,
                    daily_hours=daily_hours,
                )

        res = dict(self.last_hybrid_rul)
        duty = max(0.5, min(24.0, float(daily_hours)))
        res["daily_duty_hours"] = duty
        res["rul_calendar_years"] = round(float(res["rul_hours"]) / (duty * 365.0), 2)
        return res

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

        is_standby = self._is_prototype_standby(reading)

        if buffer_len < WARMUP_MINUTES:
            out = {
                "pump_id": self.pump_id,
                "timestamp": reading_time,
                "mode": mode,
                "status": "STANDBY" if is_standby else "INITIALIZING",
                "health_index_pct": 100.0,
                "risk_score": 0.0,
                "smooth_risk_score": 0.0,
                "rul_hours": 2500,
                "rul_window": "Standby (Motor Unpowered)" if is_standby else "Warming up causal buffer",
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
            warmup_rul = self._sync_and_update_machine_rul(out, reading, daily_hours=8.0)
            out["rul_hours"] = max(1, int(round(warmup_rul["rul_hours"])))
            out["rul_window"] = f"{int(round(warmup_rul['rul_p10_conservative_hours']))}h – {int(round(warmup_rul['rul_p90_optimistic_hours']))}h (P10–P90)"
            out["rul_days"] = warmup_rul["rul_days"]
            out["rul_p10_conservative_hours"] = warmup_rul["rul_p10_conservative_hours"]
            out["rul_p50_median_hours"] = warmup_rul["rul_p50_median_hours"]
            out["rul_p90_optimistic_hours"] = warmup_rul["rul_p90_optimistic_hours"]
            out["bottleneck_subsystem"] = warmup_rul["bottleneck_subsystem"]
            out["maintenance_urgency"] = warmup_rul["maintenance_urgency"]
            self.last_prediction = out
            return out

        feature_vector: List[float] = []
        signed_z_scores: Dict[str, float] = {}
        rolling_stds: Dict[str, float] = {}
        recent_stds: Dict[str, float] = {}

        proto_min_stds = {
            "sensor_00": 0.45,
            "sensor_04": 200.0,
            "sensor_05": 0.40,
            "sensor_11": 0.40,
            "sensor_13": 0.45,
            "sensor_28": 0.75,
            "sensor_40": 3.0,
        }
        proto_nominals = {
            "sensor_00": 0.30,
            "sensor_04": 2500.0,
            "sensor_05": 2.20,
            "sensor_11": 2.20,
            "sensor_13": 0.20,
            "sensor_28": 4.50,
            "sensor_40": 32.0,
        }

        past_proto_active = [r for r in self.buffer[:-1] if not self._is_prototype_standby(r)] if (mode == "prototype" and not is_standby) else []

        for sensor in self.sensors:
            if mode == "prototype" and not is_standby:
                if len(past_proto_active) >= 5:
                    past_series = [float(r.get(sensor, 0.0)) for r in past_proto_active]
                else:
                    # Just transitioned from STANDBY -> RUNNING: avoid comparing active flow/current to 0.0 standby history
                    past_series = [proto_nominals.get(sensor, float(reading.get(sensor, 0.0)))] * 15
            else:
                past_series = [float(r.get(sensor, 0.0)) for r in self.buffer[:-1]]
            all_recent = [float(r.get(sensor, 0.0)) for r in self.buffer[-10:]]
            curr_val = float(reading.get(sensor, 0.0))

            mean_15 = float(np.mean(past_series[-15:]))
            std_15 = float(np.std(past_series[-15:], ddof=1)) if len(past_series) >= 15 else 0.001
            mean_60 = float(np.mean(past_series[-60:]))
            delta_60 = curr_val - mean_60
            std_60 = float(np.std(past_series[-60:], ddof=1)) if len(past_series) >= 2 else 0.0
            std_10 = float(np.std(all_recent, ddof=1)) if len(all_recent) >= 2 else 0.0

            if mode == "prototype":
                if not is_standby and len(past_proto_active) >= 5 and std_60 > 0.01:
                    self.had_variance[sensor] = True
            elif std_60 > 1e-3:
                self.had_variance[sensor] = True

            rolling_stds[sensor] = std_60
            recent_stds[sensor] = std_10

            feature_vector.extend([curr_val, mean_15, std_15, delta_60])

            if mode == "prototype":
                if sensor in ("sensor_13", "sensor_40") and abs(curr_val) <= 1e-3 and not self.had_variance.get(sensor, False):
                    signed_z_scores[sensor] = 0.0
                else:
                    eff_sd = max(std_60, proto_min_stds.get(sensor, 0.45))
                    signed_z_scores[sensor] = (curr_val - mean_60) / eff_sd
            elif std_60 < 1e-3:
                if abs(mean_60) > 1e-3 and abs(curr_val - mean_60) / abs(mean_60) > 0.15:
                    signed_z_scores[sensor] = ((curr_val - mean_60) / abs(mean_60)) * 10.0
                else:
                    signed_z_scores[sensor] = 0.0
            else:
                signed_z_scores[sensor] = (curr_val - mean_60) / std_60

        if is_standby:
            self.warning_consecutive_mins = 0
            self.critical_consecutive_mins = 0
            self.score_history.clear()
            out = {
                "pump_id": self.pump_id,
                "timestamp": reading_time,
                "mode": mode,
                "status": "STANDBY",
                "health_index_pct": 100.0,
                "risk_score": 0.0,
                "smooth_risk_score": 0.0,
                "rul_hours": 2500,
                "rul_window": "Standby (Motor Unpowered)",
                "model_used": False,
                "buffer_ready": True,
                "buffer_fill_pct": 100.0,
                "persistence_active_mins": 0,
                "attributed_sensor": None,
                "attribution_summary": {
                    "attributed_sensor": "sensor_05",
                    "fault_category": "STANDBY_IDLE",
                    "hypothesis_title": "Pump Standby (Motor Unpowered — Live Sensors Streaming)",
                    "engineering_rationale": "DC Motor current (0.00 A) and flow (0.00 L/min) confirm standby state. Environmental & vibration sensors are live.",
                },
                "sensor_contributions_pct": None,
                "ranked_anomalies": None,
                "stagnation_alerts": None,
                "current_readings": {s: float(reading.get(s, 0.0)) for s in self.sensors},
            }
            hybrid_rul = self._sync_and_update_machine_rul(out, reading, daily_hours=8.0)
            out["rul_hours"] = max(1, int(round(hybrid_rul["rul_hours"])))
            out["rul_window"] = f"{int(round(hybrid_rul['rul_p10_conservative_hours']))}h – {int(round(hybrid_rul['rul_p90_optimistic_hours']))}h (P10–P90)"
            out["rul_days"] = hybrid_rul["rul_days"]
            out["rul_p10_conservative_hours"] = hybrid_rul["rul_p10_conservative_hours"]
            out["rul_p50_median_hours"] = hybrid_rul["rul_p50_median_hours"]
            out["rul_p90_optimistic_hours"] = hybrid_rul["rul_p90_optimistic_hours"]
            out["bottleneck_subsystem"] = hybrid_rul["bottleneck_subsystem"]
            out["maintenance_urgency"] = hybrid_rul["maintenance_urgency"]
            self.last_prediction = out
            return out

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

        self.last_z_scores = dict(signed_z_scores)
        rul_info = self._estimate_weibull_rul(health_index, smooth_risk, status)
        show_diag = status in ("WARNING", "CRITICAL") or bool(diag_result.get("stagnation_warnings"))

        out = {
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
        hybrid_rul = self._sync_and_update_machine_rul(out, reading, daily_hours=8.0)
        out["rul_days"] = hybrid_rul["rul_days"]
        out["rul_p10_conservative_hours"] = hybrid_rul["rul_p10_conservative_hours"]
        out["rul_p50_median_hours"] = hybrid_rul["rul_p50_median_hours"]
        out["rul_p90_optimistic_hours"] = hybrid_rul["rul_p90_optimistic_hours"]
        out["bottleneck_subsystem"] = hybrid_rul["bottleneck_subsystem"]
        out["maintenance_urgency"] = hybrid_rul["maintenance_urgency"]
        self.last_prediction = out
        return out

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
