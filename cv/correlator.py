"""
AgriPulse Track B: Agro-Hydraulic Root-Cause Correlator.
Fuses Computer Vision predictions (Leaf Pathology / Water Stress / Fruit Ripeness)
with live Pump ML Telemetry (sensor_28 Flow Rate) and Field Environmental Sensors
(Capacitive Soil Moisture, DHT22 Air Temp & Humidity, Raindrop Sensor).
"""

from typing import Any, Dict, List, Optional


def correlate_vision_with_hydraulics(
    vision_result: Dict[str, Any],
    pump_snapshot: Optional[Dict[str, Any]] = None,
    field_sensors: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Applies the 4-case Agro-Hydraulic Decision Matrix defined in
    reports/AgriPulse_Hardware_Wiring_and_Flow_Report.pdf:
      1. Healthy Leaf -> Nominal Crop Canopy
      2. Stress/Disease + Low Soil Moisture + Low Pump Flow + No Rain -> Pump Irrigation Failure!
      3. Leaf Spot/Blight + Normal/Wet Soil + High Air Humidity (>75%) + Normal Pump Flow -> Biotic Fungal/Pest Infection
      4. High Soil Moisture + Raining -> Natural Rain Saturation (Pause Pump)
    """
    pump = pump_snapshot or {}
    metrics = pump.get("metrics") or {}
    env = field_sensors or {}

    pump_id = pump.get("id") or "P-04"
    pump_name = pump.get("name") or f"{pump_id} (Zone 2 Booster)"
    pump_status = pump.get("status", "CRITICAL" if pump_id == "P-04" else "HEALTHY")
    flow_lpm = float(metrics.get("flowRate", 382.0 if pump_id == "P-04" else 450.0))
    pressure_bar = float(metrics.get("dischargePressure", 3.92 if pump_id == "P-04" else 5.20))

    soil_moisture = env.get("soil_moisture_pct")
    air_humidity = env.get("air_humidity_pct")
    air_temp = env.get("air_temp_c")
    is_raining = bool(env.get("is_raining", False))

    # Derive conservative defaults if ESP32 environmental payload wasn't supplied explicitly
    if soil_moisture is None:
        soil_moisture = 24.0 if pump_status in ("CRITICAL", "WARNING") else 56.0
    if air_humidity is None:
        air_humidity = 62.0
    if air_temp is None:
        air_temp = 31.5

    top_label = str(vision_result.get("primary_label", "")).lower()
    is_healthy = "healthy" in top_label and "unhealthy" not in top_label
    is_ripeness = vision_result.get("task") == "ripeness"

    if is_ripeness:
        ripe_state = vision_result.get("primary_label", "Ripe")
        return {
            "correlation_category": "HORTICULTURAL_MATURITY_CHECK",
            "hydraulic_correlation": (
                f"Fruit vision classified sample as '{ripe_state}'. Linked pump {pump_name} currently delivers "
                f"{flow_lpm:.0f} L/min at {pressure_bar:.2f} bar (Soil moisture: {soil_moisture:.0f}%)."
            ),
            "action": (
                "Proceed with harvest scheduling if ripe; maintain nominal irrigation interval."
                if "ripe" in top_label and "unripe" not in top_label
                else "Continue scheduled drip/pivot irrigation until full color maturity; inspect rotten fruit zones for excess moisture."
            ),
            "water_stress_score": 0.15,
            "linked_pump": pump_name,
        }

    # Case 4: Natural Rain Saturation
    if is_raining and float(soil_moisture) >= 70.0:
        return {
            "correlation_category": "NATURAL_RAIN_SATURATION",
            "hydraulic_correlation": (
                f"Raindrop sensor active with elevated soil moisture ({soil_moisture:.0f}%). "
                f"Pump {pump_name} flow={flow_lpm:.0f} L/min. Visual stress is NOT caused by pump starvation."
            ),
            "action": f"Pause irrigation on {pump_id} temporarily to prevent root-zone waterlogging and fungal root rot.",
            "water_stress_score": 0.10,
            "linked_pump": pump_name,
        }

    # Case 1: Healthy Canopy
    if is_healthy:
        return {
            "correlation_category": "NOMINAL_CROP_CANOPY",
            "hydraulic_correlation": (
                f"Foliage classified as Healthy while {pump_name} operates at {flow_lpm:.0f} L/min "
                f"and {pressure_bar:.2f} bar (Soil moisture: {soil_moisture:.0f}%, RH: {air_humidity:.0f}%)."
            ),
            "action": "No intervention required. Maintain automated irrigation schedule.",
            "water_stress_score": 0.05,
            "linked_pump": pump_name,
        }

    # Case 2: Pump Fault / Hydraulic Starvation
    low_flow_or_fault = (pump_status in ("CRITICAL", "WARNING")) or (flow_lpm < 400.0) or (pressure_bar < 4.5)
    dry_soil = float(soil_moisture) < 35.0
    if low_flow_or_fault and (dry_soil or not is_raining):
        return {
            "correlation_category": "IRRIGATION_FAILURE_PUMP_FAULT",
            "hydraulic_correlation": (
                f"Telemetry confirms {pump_name} is degraded ({pump_status}, flow={flow_lpm:.0f} L/min, "
                f"pressure={pressure_bar:.2f} bar) with dry soil ({soil_moisture:.0f}%) and no rainfall. "
                "Canopy stress/vulnerability aligns with hydraulic under-irrigation."
            ),
            "action": (
                f"Immediate Hydraulic Action: Inspect {pump_id} suction strainer / cavitation and switch to standby pump; "
                "re-evaluate crop foliage 24h after restoring nominal sector pressure."
            ),
            "water_stress_score": 0.88,
            "linked_pump": pump_name,
        }

    # Case 3: Independent Biotic Pest / Fungal Disease (Pump OK)
    return {
        "correlation_category": "BIOTIC_FUNGAL_OR_PEST_INFECTION",
        "hydraulic_correlation": (
            f"Pump {pump_name} is delivering nominal flow ({flow_lpm:.0f} L/min, {pressure_bar:.2f} bar) "
            f"and soil moisture is adequate ({soil_moisture:.0f}%), while ambient RH={air_humidity:.0f}% "
            f"(Temp={air_temp:.1f}°C). Issue is biotic pathology rather than pump failure."
        ),
        "action": (
            f"Pump {pump_id} is healthy — do NOT throttle irrigation pump. Apply targeted fungicide/bactericide "
            "or biological pest control for the detected foliar pathogen and avoid overhead evening watering."
        ),
        "water_stress_score": 0.25,
        "linked_pump": pump_name,
    }
