"""Pydantic schemas for real-time pump prediction, diagnostics, and RAG work orders."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SensorReadingInput(BaseModel):
    pump_id: str = Field(default="P-04", description="Unique pump telemetry identifier")
    timestamp: Optional[datetime] = Field(default=None, description="ISO-8601 UTC timestamp of reading")
    mode: Optional[str] = Field(
        default="industrial",
        description="'industrial' for full-scale pump, or 'prototype' for 12V DC test rig",
    )
    sensor_00: float = Field(description="Motor Drive-End Bearing Radial Vibration")
    sensor_04: Optional[float] = Field(default=634.0, description="Motor Shaft Rotational Speed")
    sensor_05: float = Field(description="Motor Current Phase A / DC Current")
    sensor_11: Optional[float] = Field(default=None, description="Motor Current Phase B (defaults to Phase A if DC)")
    sensor_13: float = Field(description="Coupling Axial Vibration")
    sensor_28: float = Field(description="Discharge Flow / Stage-2 Impeller Speed")
    sensor_40: float = Field(description="Thrust Bearing Housing Temperature")
    sensor_48: Optional[float] = Field(default=None, description="Inlet / Discharge Pressure (Optional)")
    # Optional field environmental sensors for CV Agro-Hydraulic Correlation
    soil_moisture_pct: Optional[float] = Field(default=None, description="Capacitive Soil Moisture %")
    air_temp_c: Optional[float] = Field(default=None, description="DHT22 Ambient Air Temp °C")
    air_humidity_pct: Optional[float] = Field(default=None, description="DHT22 Ambient Humidity %")
    is_raining: Optional[bool] = Field(default=None, description="Raindrop Module State")


class RankedAttributionItem(BaseModel):
    sensor_id: str
    sensor_name: str
    subsystem: str
    deviation_direction: str
    z_score: float
    contribution_pct: float
    fmea_reference: str


class DiagnosticSummary(BaseModel):
    attributed_sensor: str
    sensor_name: str
    subsystem: str
    direction: str
    deviation_z_score: float
    fault_category: str
    hypothesis_title: str
    engineering_rationale: str
    fmea_reference_file: str
    recommended_primary_action: str
    methodology_note: str
    urgency: str


class PredictionOutput(BaseModel):
    pump_id: str
    timestamp: datetime
    mode: str
    status: str  # INITIALIZING, NORMAL, WARNING, CRITICAL
    health_index_pct: float
    risk_score: float
    smooth_risk_score: float
    rul_hours: Optional[int] = None
    rul_window: Optional[str] = None
    model_used: bool
    buffer_ready: bool
    buffer_fill_pct: float
    persistence_active_mins: int
    attributed_sensor: Optional[str] = None
    attribution_summary: Optional[DiagnosticSummary] = None
    sensor_contributions_pct: Optional[Dict[str, float]] = None
    ranked_anomalies: Optional[List[RankedAttributionItem]] = None
    stagnation_alerts: Optional[List[Dict[str, Any]]] = None
    current_readings: Optional[Dict[str, float]] = None


class AIChatRequest(BaseModel):
    user_query: str = Field(description="Technician question or troubleshooting query")
    pump_id: Optional[str] = Field(default="P-04", description="Monitored pump asset identifier")
    sensor_diagnostics: Optional[Dict[str, Any]] = Field(
        default=None, description="Current telemetry and diagnostic payload from /predict"
    )


class AIChatResponse(BaseModel):
    response: str
    timestamp: datetime
    model: str = "llama-3.3-70b-versatile"
    data_provenance: Optional[str] = "RAG_CHROMA_FMEA"
    sources: Optional[List[str]] = None


class WorkOrderRequest(BaseModel):
    pump_id: Optional[str] = Field(default="P-04", description="Monitored pump asset identifier")
    sensor_diagnostics: Dict[str, Any] = Field(
        description="Active diagnostic payload from /predict requiring work order"
    )


class WorkOrderResponse(BaseModel):
    work_order_id: str
    pump_id: str
    generated_at: str
    urgency: str
    failure_diagnosis: str
    standards_reference: str
    immediate_mitigation: List[str]
    loto_safety_steps: List[str]
    inspection_checklist: List[str]
    required_parts_and_tools: List[str]
    estimated_downtime_hours: float
    llm_generated: bool
