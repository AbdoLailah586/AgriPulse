"""
Industrial Multi-Variate Diagnostic & Statistical Attribution Engine.
Target Asset: Centrifugal Pumping System (IBM Telemetry Archive & AgriPulse Test Rig)

Implements:
1. Signed Directional Deviation Signatures (ELEVATED vs DEPRESSED combinations).
2. Sensor Stagnation & Decoupling Detector (catching hard-zero dropouts and sudden flatlines,
   including sensor_13 decoupling, without false alarms on constant simulated/prototype inputs).
3. Relative Sensor Contribution Matrix for Dashboard Visualization.
4. RAG-Ready Context Payloads conforming to Industrial FMEA standards.
"""

from typing import Dict, Any, List, Optional

SENSOR_ROLES = {
    "sensor_00": {
        "name": "Motor Drive-End Casing Radial Vibration",
        "subsystem": "Motor Drive-End Bearing Assembly",
        "nominal_range": (1.1, 2.5),
        "hardware_sensor": "ADXL345 #1 (I2C 0x53)",
        "fmea_ref": "fmea_centrifugal_pump_bearings.md",
    },
    "sensor_04": {
        "name": "Motor Shaft Rotational Speed",
        "subsystem": "Drive Shaft & Motor Rotor",
        "nominal_range": (625.0, 645.0),
        "hardware_sensor": "Optical Tachometer / Prototype Nominal Proxy",
        "fmea_ref": "fmea_motor_overload_and_electrical.md",
    },
    "sensor_05": {
        "name": "Motor Stator Current Draw",
        "subsystem": "Motor Stator & Electrical Feed",
        "nominal_range": (70.0, 82.0),
        "hardware_sensor": "ACS712 20A via ADS1115 A0 / SCT-013",
        "fmea_ref": "fmea_motor_overload_and_electrical.md",
    },
    "sensor_11": {
        "name": "Motor Secondary Current Tap",
        "subsystem": "Electrical Feed Circuit",
        "nominal_range": (44.0, 56.0),
        "hardware_sensor": "Phase B CT / Replicated DC Current in Prototype Mode",
        "fmea_ref": "fmea_motor_overload_and_electrical.md",
    },
    "sensor_13": {
        "name": "Coupling Guard Vibration Velocity",
        "subsystem": "Flexible Shaft Coupling Assembly",
        "nominal_range": (1.4, 3.2),
        "hardware_sensor": "ADXL345 #2 (I2C 0x1D)",
        "fmea_ref": "fmea_coupling_misalignment_and_wear.md",
    },
    "sensor_28": {
        "name": "Discharge Flow / Stage-2 Impeller Speed Proxy",
        "subsystem": "Hydraulic Volute & Discharge Line",
        "nominal_range": (1020.0, 1080.0),
        "hardware_sensor": "YF-S201B Turbine Flow Sensor (GPIO 34)",
        "fmea_ref": "fmea_hydraulic_cavitation_and_clogging.md",
    },
    "sensor_40": {
        "name": "Thrust Bearing Housing Temperature",
        "subsystem": "Thrust Bearing Housing & Lubrication",
        "nominal_range": (45.0, 65.0),
        "hardware_sensor": "DS18B20 Waterproof Probe (1-Wire GPIO 4)",
        "fmea_ref": "fmea_centrifugal_pump_bearings.md",
    },
}

# Physically wired sensors on the 12V DC prototype rig (sensor_04 & sensor_11 are optional/proxied)
PROTOTYPE_ACTIVE_SENSORS = {"sensor_00", "sensor_05", "sensor_13", "sensor_28", "sensor_40"}


class IndustrialDiagnosticEngine:
    """Directional Multi-Variate Diagnostic Engine."""

    def __init__(self, roles: Dict[str, Any] = SENSOR_ROLES):
        self.roles = roles

    def check_sensor_stagnation(
        self,
        current_readings: Dict[str, float],
        sensor_rolling_stds: Optional[Dict[str, float]] = None,
        sensor_recent_stds: Optional[Dict[str, float]] = None,
        sensor_had_variance: Optional[Dict[str, bool]] = None,
        mode: str = "industrial",
    ) -> List[Dict[str, Any]]:
        """
        Detects physical sensor flatlining or decoupling (Event 5 signature):
        1. Hard-zero dropout on any active channel while the asset is otherwise energized.
        2. Sudden collapse of recent variance (< 1e-4) on a channel that previously varied.
        Avoids false positives on synthesized/static proxy channels in prototype mode or
        synthetic constant baselines during tests.
        """
        decoupled_sensors: List[Dict[str, Any]] = []
        if not current_readings:
            return decoupled_sensors

        active_set = PROTOTYPE_ACTIVE_SENSORS if mode == "prototype" else set(self.roles.keys())
        if mode == "prototype":
            pump_running = (float(current_readings.get("sensor_05", 0.0) or 0.0) > 0.05) or (
                float(current_readings.get("sensor_28", 0.0) or 0.0) > 0.1
            )
            if not pump_running:
                # Benchtop rig is unpowered / STANDBY: optional or unpowered channels must not trigger decoupling alarms
                return decoupled_sensors
            any_energized = True
        else:
            any_energized = any(float(v or 0.0) > 0.0 for v in current_readings.values())

        for sensor in sorted(active_set):
            curr_val = float(current_readings.get(sensor, 0.0) or 0.0)
            std_60 = (sensor_rolling_stds or {}).get(sensor)
            std_10 = (sensor_recent_stds or {}).get(sensor)
            had_var = (sensor_had_variance or {}).get(sensor, False)

            if mode == "prototype" and sensor in ("sensor_13", "sensor_40") and abs(curr_val) <= 1e-3 and not had_var:
                continue

            hard_zero_dropout = (abs(curr_val) <= 1e-4) and any_energized and (mode == "industrial" or had_var)
            sudden_freeze = bool(had_var and std_10 is not None and std_10 < 1e-4)
            dead_industrial_flatline = (
                mode == "industrial"
                and std_60 is not None
                and std_60 < 1e-4
                and had_var
            )

            if hard_zero_dropout or sudden_freeze or dead_industrial_flatline:
                meta = self.roles.get(sensor, {})
                reason = (
                    "dropped abruptly to 0.0 while machine remains energized"
                    if hard_zero_dropout
                    else "froze with zero variance (< 1e-4) after active signal history"
                )
                decoupled_sensors.append({
                    "sensor_id": sensor,
                    "sensor_name": meta.get("name", sensor),
                    "subsystem": meta.get("subsystem", "Instrumentation"),
                    "fault_code": "SENSOR_DECOUPLING_OR_FLATLINE",
                    "severity": "CRITICAL",
                    "description": (
                        f"Telemetry signal on {sensor} {reason}. "
                        "Indicates transducer disconnect, loose I2C/analog harness, or ADC channel fault (Event 5 signature)."
                    ),
                })

        return decoupled_sensors

    def synthesize_diagnostic_hypothesis(
        self,
        signed_z: Dict[str, float],
        stagnated_alerts: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Applies directional multi-sensor correlation rules across 10 industrial failure modes."""
        if stagnated_alerts:
            stagnant_s = stagnated_alerts[0]
            affected_ids = ", ".join(a["sensor_id"] for a in stagnated_alerts)
            return {
                "fault_category": "HARDWARE_INSTRUMENTATION_FAULT",
                "subsystem": stagnant_s["subsystem"],
                "hypothesis_title": f"Telemetry Signal Flatline / Sensor Decoupling ({affected_ids})",
                "engineering_rationale": stagnant_s["description"],
                "fmea_document": "fmea_sensor_stagnation_and_decoupling.md",
                "primary_action": f"Inspect electrical wiring, I2C bus/pull-ups, and transducer mounting for {affected_ids} immediately.",
            }

        z_13 = signed_z.get("sensor_13", 0.0)
        z_00 = signed_z.get("sensor_00", 0.0)
        z_05 = signed_z.get("sensor_05", 0.0)
        z_11 = signed_z.get("sensor_11", 0.0)
        z_04 = signed_z.get("sensor_04", 0.0)
        z_28 = signed_z.get("sensor_28", 0.0)
        z_40 = signed_z.get("sensor_40", 0.0)

        if z_00 > 2.5 and z_13 > 2.5 and z_04 < -1.0:
            return {
                "fault_category": "STRUCTURAL_FOUNDATION_LOOSENESS",
                "subsystem": "Baseplate & Foundation Structure",
                "hypothesis_title": "Structural Looseness, Soft Foot, or Degraded Foundation Anchor Bolts",
                "engineering_rationale": (
                    f"Concurrent non-linear vibration amplification across motor casing (+{z_00:.1f} sigma) "
                    f"and coupling (+{z_13:.1f} sigma) with rotational slip."
                ),
                "fmea_document": "fmea_structural_foundation_looseness.md",
                "primary_action": "Check hold-down anchor bolt torques (120 Nm spec); inspect motor feet for soft-foot deflection (<0.05 mm).",
            }

        if z_13 > 2.0:
            if z_00 > 1.5:
                rationale = (
                    "Severe axial vibration on coupling guard accompanied by correlated "
                    "radial vibration transmission across the motor drive-end bearing."
                )
            else:
                rationale = (
                    "Localized axial vibration surge across coupling hub indicating "
                    "elastomeric spider insert wear or dynamic misalignment."
                )
            return {
                "fault_category": "MECHANICAL_COUPLING_ALIGNMENT",
                "subsystem": "Flexible Shaft Coupling Assembly",
                "hypothesis_title": "Coupling Angular/Parallel Misalignment or Spider Element Degradation",
                "engineering_rationale": rationale,
                "fmea_document": "fmea_coupling_misalignment_and_wear.md",
                "primary_action": "Check coupling gap runout with dial indicator and inspect polyurethane spider insert for shredding.",
            }

        if z_05 < -2.0 and z_40 > 1.5:
            return {
                "fault_category": "HYDRAULIC_DRY_RUNNING",
                "subsystem": "Volute Suction & Mechanical Seal Assembly",
                "hypothesis_title": "Pump Dry Running, Loss of Suction Prime, or Air Pocket Ingestion",
                "engineering_rationale": (
                    f"Drastic motor current drop ({z_05:.1f} sigma, no-load state) accompanied by "
                    f"elevated seal/bearing temperature (+{z_40:.1f} sigma)."
                ),
                "fmea_document": "fmea_dry_running_and_loss_of_prime.md",
                "primary_action": "Stop pump immediately to protect mechanical seal faces; verify intake pit liquid level and re-prime volute.",
            }

        if z_28 < -2.0 and z_00 > 1.8:
            return {
                "fault_category": "HYDRAULIC_CAVITATION_EROSION",
                "subsystem": "First & Second Stage Impellers / Discharge",
                "hypothesis_title": "Hydraulic Cavitation, Suction Strainer Blockage, or Low NPSH Available",
                "engineering_rationale": (
                    f"Delivery performance/flow collapse ({z_28:.1f} sigma) coupled with "
                    f"high-frequency acoustic casing vibration (+{z_00:.1f} sigma)."
                ),
                "fmea_document": "fmea_hydraulic_cavitation_and_clogging.md",
                "primary_action": "Measure suction vacuum (<0.4 bar allowed); inspect intake foot valve flapper for sediment or silt obstruction.",
            }

        if z_05 > 2.0 and (z_28 < -1.5 or z_04 < -1.5):
            return {
                "fault_category": "ELECTRICAL_HYDRAULIC_BINDING",
                "subsystem": "Pump Volute & Impeller Vanes",
                "hypothesis_title": "Hydraulic Binding, Silt Clogging, or Excessive Impeller Friction",
                "engineering_rationale": (
                    f"Motor current elevated (+{z_05:.1f} sigma) while delivery/speed depressed ({z_28:.1f} sigma), "
                    "indicating mechanical drag or discharge throttling inside volute."
                ),
                "fmea_document": "fmea_hydraulic_cavitation_and_clogging.md",
                "primary_action": "Check pump suction strainer and discharge valve for blockage; turn shaft by hand to verify free rotation.",
            }

        if abs(z_05 - z_11) > 2.0 and max(z_05, z_11) > 1.8:
            return {
                "fault_category": "ELECTRICAL_PHASE_IMBALANCE",
                "subsystem": "Motor Stator & Electrical Feed Circuit",
                "hypothesis_title": "Three-Phase Electrical Supply Imbalance or Single-Phasing Risk",
                "engineering_rationale": (
                    f"Divergence between Phase A ({z_05:.1f} sigma) and Phase B ({z_11:.1f} sigma) "
                    "indicates utility voltage unbalance or high-resistance terminal."
                ),
                "fmea_document": "fmea_motor_overload_and_electrical.md",
                "primary_action": "Measure line-to-line voltages and phase currents with True-RMS clamp meter; inspect MCC contacts.",
            }

        if z_40 > 2.0 and abs(z_00) < 1.8:
            return {
                "fault_category": "BEARING_LUBRICATION_STARVATION",
                "subsystem": "Thrust Bearing Housing",
                "hypothesis_title": "Thrust Bearing Lubrication Breakdown / Early Thermal Distress",
                "engineering_rationale": (
                    f"Bearing temperature elevated (+{z_40:.1f} sigma) prior to severe vibration spike, "
                    "indicating lubricant oxidation or grease starvation."
                ),
                "fmea_document": "fmea_centrifugal_pump_bearings.md",
                "primary_action": "Verify bearing grease cavity level; inspect mechanical seal for leakage spraying into housing.",
            }

        if z_00 > 2.0 and abs(z_13) < 1.5:
            return {
                "fault_category": "MECHANICAL_ROTOR_UNBALANCE",
                "subsystem": "Motor & Pump Rotating Assembly",
                "hypothesis_title": "Dynamic Rotor Unbalance or Non-Uniform Impeller Erosion",
                "engineering_rationale": (
                    f"Isolated radial casing vibration surge (+{z_00:.1f} sigma) with stable coupling vibration, "
                    "characteristic of 1X rotor unbalance."
                ),
                "fmea_document": "fmea_dynamic_rotor_unbalance.md",
                "primary_action": "Clean sediment/scale deposits from impeller vanes; perform dynamic field balancing (ISO 1940 Grade G2.5).",
            }

        if z_00 > 2.0 and z_40 > 1.5:
            return {
                "fault_category": "BEARING_MECHANICAL_FATIGUE",
                "subsystem": "Motor Drive-End Bearing Assembly",
                "hypothesis_title": "Bearing Raceway Flaking, Ball Spalling, or Mechanical Wear",
                "engineering_rationale": (
                    f"Co-elevated radial vibration (+{z_00:.1f} sigma) and bearing temperature (+{z_40:.1f} sigma) "
                    "indicating progressive rolling-element bearing degradation."
                ),
                "fmea_document": "fmea_centrifugal_pump_bearings.md",
                "primary_action": "Measure vibration envelope acceleration (RMS mm/s); schedule bearing replacement (SKF 6308/6312).",
            }

        primary_sensor = max(signed_z, key=lambda s: abs(signed_z.get(s, 0.0)))
        meta = self.roles.get(primary_sensor, {})
        direction = "ELEVATED" if signed_z[primary_sensor] > 0 else "DEPRESSED"

        return {
            "fault_category": "GENERAL_PROCESS_DEVIATION",
            "subsystem": meta.get("subsystem", "General Pumping Train"),
            "hypothesis_title": f"Telemetry Anomaly on {meta.get('name', primary_sensor)} ({direction})",
            "engineering_rationale": f"Significant deviation ({signed_z[primary_sensor]:.1f} sigma) observed against 60-min rolling baseline.",
            "fmea_document": meta.get("fmea_ref", "fmea_centrifugal_pump_bearings.md"),
            "primary_action": f"Inspect operating parameters associated with {primary_sensor}.",
        }

    def attribute_anomaly(
        self,
        signed_z_scores: Dict[str, float],
        alert_status: str,
        risk_score: float,
        health_index_pct: float,
        current_readings: Optional[Dict[str, float]] = None,
        sensor_rolling_stds: Optional[Dict[str, float]] = None,
        sensor_recent_stds: Optional[Dict[str, float]] = None,
        sensor_had_variance: Optional[Dict[str, bool]] = None,
        mode: str = "industrial",
    ) -> Dict[str, Any]:
        """Executes complete multi-variate diagnostic pipeline."""
        if not signed_z_scores:
            return {
                "attributed_sensor": "UNKNOWN",
                "attribution_summary": None,
                "sensor_contributions_pct": {},
                "ranked_anomalies": [],
                "stagnation_warnings": [],
            }

        stagnated_alerts = self.check_sensor_stagnation(
            current_readings=current_readings or {},
            sensor_rolling_stds=sensor_rolling_stds,
            sensor_recent_stds=sensor_recent_stds,
            sensor_had_variance=sensor_had_variance,
            mode=mode,
        )

        magnitudes = {}
        for s, z in signed_z_scores.items():
            abs_z = abs(z)
            magnitudes[s] = max(0.0, abs_z - 1.5) if abs_z > 1.5 else 0.0

        total_mag = sum(magnitudes.values())
        if total_mag > 1e-4:
            contributions = {s: round((mag / total_mag) * 100.0, 1) for s, mag in magnitudes.items()}
        else:
            contributions = {s: round(100.0 / len(signed_z_scores), 1) for s in signed_z_scores}

        hypothesis_data = self.synthesize_diagnostic_hypothesis(signed_z_scores, stagnated_alerts)

        if stagnated_alerts:
            primary_sensor = stagnated_alerts[0]["sensor_id"]
        else:
            primary_sensor = max(signed_z_scores, key=lambda s: abs(signed_z_scores.get(s, 0.0)))

        primary_z = signed_z_scores.get(primary_sensor, 0.0)
        direction = "ELEVATED" if primary_z >= 0 else "DEPRESSED"

        summary = {
            "attributed_sensor": primary_sensor,
            "sensor_name": self.roles.get(primary_sensor, {}).get("name", primary_sensor),
            "subsystem": hypothesis_data["subsystem"],
            "direction": direction,
            "deviation_z_score": round(float(primary_z), 2),
            "fault_category": hypothesis_data["fault_category"],
            "hypothesis_title": hypothesis_data["hypothesis_title"],
            "engineering_rationale": hypothesis_data["engineering_rationale"],
            "fmea_reference_file": hypothesis_data["fmea_document"],
            "recommended_primary_action": hypothesis_data["primary_action"],
            "methodology_note": (
                "Multi-sensor directional heuristic based on 60-min baseline deviation; "
                "serves as explainable hypothesis for RAG work orders."
            ),
            "urgency": "CRITICAL" if alert_status == "CRITICAL" else "HIGH",
        }

        ranked_list = []
        for s in sorted(signed_z_scores.keys(), key=lambda k: abs(signed_z_scores[k]), reverse=True):
            z_val = signed_z_scores[s]
            s_meta = self.roles.get(s, {})
            ranked_list.append({
                "sensor_id": s,
                "sensor_name": s_meta.get("name", s),
                "subsystem": s_meta.get("subsystem", "Assembly"),
                "deviation_direction": "ELEVATED" if z_val >= 0 else "DEPRESSED",
                "z_score": round(float(z_val), 2),
                "contribution_pct": contributions.get(s, 0.0),
                "fmea_reference": s_meta.get("fmea_ref", "fmea_centrifugal_pump_bearings.md"),
            })

        return {
            "attributed_sensor": primary_sensor,
            "attribution_summary": summary,
            "sensor_contributions_pct": contributions,
            "ranked_anomalies": ranked_list,
            "stagnation_warnings": stagnated_alerts,
        }


pump_diagnostics = IndustrialDiagnosticEngine()
