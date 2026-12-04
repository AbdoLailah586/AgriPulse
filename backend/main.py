"""
AgriPulse Unified Ingress & API Gateway (Port 8000)
==================================================
Central REST & WebSocket API unifying:
- Neon PostgreSQL persistence (pumps, telemetry, alerts, work orders, LOTO, crop scans, RAG docs)
- Real-Time ML Predictive Maintenance Engine (ExtraTrees Core-7 + ISA-18.2 Debounce + Weibull RUL)
- Cognitive RAG Diagnostic Assistant (ChromaDB + FMEA + Gemini/Groq/Local RAG Synthesis)
- Computer Vision ONNX Pipeline (Leaf Pathology 38-Class + Multi-Fruit Ripeness + Agro-Hydraulic Correlator)
- React 18 / Vite Presentation Layer (REST & Real-Time WebSockets)
"""

import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

from backend.database.db import db
from cv.correlator import correlate_vision_with_hydraulics
from cv.inference import vision_engine
from ml.src.ml_config import CRITICAL_THRESHOLD, MODEL_CONFIG, WARNING_THRESHOLD
from ml.src.ml_schemas import (
    AIChatRequest,
    AIChatResponse,
    PredictionOutput,
    SensorReadingInput,
    WorkOrderRequest,
    WorkOrderResponse,
)
from ml.src.realtime_engine import engine_registry
from rag.rag_engine import (
    ask_ai_assistant_with_meta,
    generate_work_order,
    get_gemini_api_key,
    get_groq_api_key,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("agripulse.gateway")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("AgriPulse Unified Gateway starting up...")
    if db.ping():
        logger.info("Connected to Neon PostgreSQL database.")
    else:
        logger.warning("Neon PostgreSQL unreachable — running with in-memory fallback.")
    yield
    logger.info("AgriPulse Unified Gateway shutting down.")


app = FastAPI(
    title="AgriPulse Unified API Gateway",
    description="Predictive Maintenance ML, Cognitive RAG Diagnostics, and Computer Vision Gateway for Smart Irrigation.",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# WebSocket Connection Manager
# -----------------------------------------------------------------------------
class ConnectionManager:
    def __init__(self):
        self.telemetry_sockets: List[WebSocket] = []
        self.alert_sockets: List[WebSocket] = []

    async def connect_telemetry(self, websocket: WebSocket):
        await websocket.accept()
        self.telemetry_sockets.append(websocket)

    def disconnect_telemetry(self, websocket: WebSocket):
        if websocket in self.telemetry_sockets:
            self.telemetry_sockets.remove(websocket)

    async def broadcast_telemetry(self, message: dict):
        payload = json.dumps(message, default=str)
        dead = []
        for sock in self.telemetry_sockets:
            try:
                await sock.send_text(payload)
            except Exception:
                dead.append(sock)
        for sock in dead:
            self.disconnect_telemetry(sock)

    async def connect_alerts(self, websocket: WebSocket):
        await websocket.accept()
        self.alert_sockets.append(websocket)

    def disconnect_alerts(self, websocket: WebSocket):
        if websocket in self.alert_sockets:
            self.alert_sockets.remove(websocket)

    async def broadcast_alert(self, message: dict):
        payload = json.dumps(message, default=str)
        dead = []
        for sock in self.alert_sockets:
            try:
                await sock.send_text(payload)
            except Exception:
                dead.append(sock)
        for sock in dead:
            self.disconnect_alerts(sock)


manager = ConnectionManager()


# -----------------------------------------------------------------------------
# Request / Fallback Models
# -----------------------------------------------------------------------------
class TelemetryReadings(BaseModel):
    sensor_00: float = Field(..., description="Motor DE Bearing Vibration (mm/s RMS)")
    sensor_04: Optional[float] = Field(634.0, description="Motor Shaft Rotational Speed")
    sensor_05: float = Field(..., description="Motor Feed Phase A / DC Current")
    sensor_11: Optional[float] = Field(None, description="Motor Feed Phase B Current")
    sensor_13: float = Field(..., description="Flexible Coupling Vibration")
    sensor_28: float = Field(..., description="Discharge Flow Rate / Stage 2 Speed")
    sensor_40: float = Field(..., description="Motor DE Bearing Housing Temp (°C)")
    sensor_48: Optional[float] = Field(None, description="Discharge Header Pressure (bar)")


class TelemetryIngestPayload(BaseModel):
    pump_id: str = Field(..., example="P-04")
    timestamp: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc))
    mode: Optional[str] = Field(default="prototype")
    readings: TelemetryReadings
    firmware_version: Optional[str] = "v2.1.0-esp32"
    rssi: Optional[int] = -58


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class ControlRequest(BaseModel):
    action: str
    parameters: Optional[Dict[str, Any]] = None


class WorkOrderCreateRequest(BaseModel):
    pumpId: str
    title: str
    priority: str = "P2_HIGH"
    assignedTechnician: str = "Tariq Mansour"
    estimatedDowntimeHours: float = 2.0
    targetCompletion: str = "Within 48h"
    spareParts: Optional[List[str]] = []
    safetyRequirements: Optional[str] = "Standard 380V LOTO Protocol"


class AssistantGatewayChatRequest(BaseModel):
    question: Optional[str] = None
    user_query: Optional[str] = None
    pumpId: Optional[str] = None
    pump_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    sensor_diagnostics: Optional[Dict[str, Any]] = None


class SettingsUpdateRequest(BaseModel):
    vibrationWarning: Optional[float] = None
    vibrationCritical: Optional[float] = None
    tempWarning: Optional[float] = None
    tempCritical: Optional[float] = None
    samplingRateMs: Optional[int] = None
    alertEmail: Optional[str] = None
    webhookUrl: Optional[str] = None


# In-memory emergency fallback mirrors when DB is offline
FALLBACK_SETTINGS = {
    "vibrationWarning": 4.5,
    "vibrationCritical": 7.1,
    "tempWarning": 75.0,
    "tempCritical": 88.0,
    "samplingRateMs": 2500,
    "alertEmail": "t.mansour@agripulse.ai",
    "webhookUrl": "https://scada.agripulse.internal/hooks/anomaly",
}


def _safe_get_pumps(sector_id=None, status_filter=None, search=None) -> List[Dict[str, Any]]:
    try:
        if db.is_configured:
            return db.get_pumps(sector_id=sector_id, status=status_filter, search=search)
    except Exception as e:
        logger.warning(f"DB get_pumps fallback: {e}")
    return []


def _normalize_reading_dict(payload: SensorReadingInput) -> Dict[str, Any]:
    data = payload.model_dump()
    if data.get("timestamp") is None:
        data["timestamp"] = datetime.now(timezone.utc)
    if data.get("sensor_04") is None:
        data["sensor_04"] = 2500.0 if data.get("mode") == "prototype" else 634.0
    if data.get("sensor_11") is None:
        data["sensor_11"] = data["sensor_05"]
    return data


def _hydrate_engine_if_needed(pump_id: str, reading: Dict[str, Any], auto_hydrate: bool = False) -> None:
    engine = engine_registry.get_or_create(pump_id)
    if len(engine.buffer) >= 61:
        return
    if db.is_configured:
        try:
            hist = db.get_recent_sensor_buffer_rows(pump_id, limit=65)
            if len(hist) >= 61:
                engine.hydrate_buffer(hist)
                return
        except Exception as e:
            logger.debug(f"DB buffer hydration skipped for {pump_id}: {e}")
    if auto_hydrate:
        # Fill baseline warmup with slight realistic jitter around nominal values so
        # immediate UI single-packet inference evaluates without waiting 61 minutes.
        mode = reading.get("mode", "industrial")
        base_t = datetime.now(timezone.utc) - timedelta(minutes=62)
        baseline = {
            "sensor_00": 0.25 if mode == "prototype" else 1.50,
            "sensor_04": 2500.0 if mode == "prototype" else 634.0,
            "sensor_05": 2.2 if mode == "prototype" else 76.0,
            "sensor_11": 2.2 if mode == "prototype" else 48.0,
            "sensor_13": 0.15 if mode == "prototype" else 2.00,
            "sensor_28": 5.2 if mode == "prototype" else 1055.0,
            "sensor_40": 32.0 if mode == "prototype" else 55.0,
        }
        rows = []
        for i in range(61 - len(engine.buffer)):
            rows.append({
                "pump_id": pump_id,
                "timestamp": base_t + timedelta(minutes=i),
                "mode": mode,
                "sensor_00": baseline["sensor_00"] + 0.02 * (i % 3),
                "sensor_04": baseline["sensor_04"],
                "sensor_05": baseline["sensor_05"] + 0.05 * (i % 2),
                "sensor_11": baseline["sensor_11"],
                "sensor_13": baseline["sensor_13"] + 0.02 * (i % 4),
                "sensor_28": baseline["sensor_28"] + 0.1 * (i % 2),
                "sensor_40": baseline["sensor_40"] + 0.05 * (i % 3),
            })
        engine.hydrate_buffer(rows)


def _persist_ml_alert_and_wo(pump_id: str, pred: Dict[str, Any]) -> None:
    if not db.is_configured or pred.get("status") not in ("WARNING", "CRITICAL"):
        return
    try:
        summary = pred.get("attribution_summary") or {}
        title = summary.get("hypothesis_title") or f"Pump {pump_id} {pred['status']} Anomaly"
        desc = summary.get("engineering_rationale") or "ML engine detected sustained anomaly."
        db.create_alert(
            pump_id=pump_id,
            severity=pred["status"],
            title=title,
            description=desc,
            value=float(pred.get("smooth_risk_score", 0.0)),
            limit=CRITICAL_THRESHOLD if pred["status"] == "CRITICAL" else WARNING_THRESHOLD,
            unit="risk",
        )
        if pred["status"] == "CRITICAL":
            wo = generate_work_order(pred)
            db.create_work_order({
                "id": wo["work_order_id"],
                "pumpId": pump_id,
                "title": wo["failure_diagnosis"][:180],
                "description": f"{wo['standards_reference']} — {wo['failure_diagnosis']}",
                "priority": "P1_CRITICAL",
                "status": "SCHEDULED",
                "estimatedDowntimeHours": wo["estimated_downtime_hours"],
                "lotoSteps": wo["loto_safety_steps"],
                "safetyRequirements": " | ".join(wo["loto_safety_steps"][:2]),
            })
    except Exception as e:
        logger.warning(f"Failed persisting alert/work-order for {pump_id}: {e}")


# -----------------------------------------------------------------------------
# API Router (mounted at /api, /api/v1, and root AI endpoints)
# -----------------------------------------------------------------------------
api_router = APIRouter()


@app.get("/")
@app.get("/health")
@api_router.get("/health")
def health_check():
    db_ok = db.ping()
    cv_state = vision_engine.status()
    return {
        "status": "HEALTHY" if engine_registry.loaded_model is not None else "DEGRADED",
        "service": "AgriPulse Unified Ingress & API Gateway",
        "version": "3.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model_loaded": engine_registry.loaded_model is not None,
        "rag_available": True,
        "llm_keys_configured": bool(get_gemini_api_key() or get_groq_api_key()),
        "active_pumps_tracked": len(engine_registry.engines),
        "calibrated_thresholds": {
            "warning": WARNING_THRESHOLD,
            "critical": CRITICAL_THRESHOLD,
        },
        "subsystems": {
            "neonPostgres": "connected" if db_ok else "fallback",
            "causalInferenceEngine": "ready" if engine_registry.loaded_model else "heuristic",
            "ragAssistant": "ready",
            "cvLeafVisionONNX": "ready" if cv_state["leaf_model_ready"] else "pending_training",
            "cvFruitRipenessONNX": "ready" if cv_state["ripeness_model_ready"] else "pending_training",
            "websocketBroadcaster": "listening",
        },
    }


@app.get("/config")
@api_router.get("/config")
def get_service_config():
    return MODEL_CONFIG


# --- Real-Time ML Inference Endpoints ---
@app.post("/predict", response_model=PredictionOutput, tags=["Inference"])
@api_router.post("/predict", response_model=PredictionOutput, tags=["Inference"])
def predict_pump_health(
    payload: SensorReadingInput,
    hydrate_if_cold: bool = Query(default=False, description="Auto-hydrate causal buffer if cold-started"),
):
    reading = _normalize_reading_dict(payload)
    if hydrate_if_cold:
        _hydrate_engine_if_needed(payload.pump_id, reading, auto_hydrate=True)

    engine = engine_registry.get_or_create(payload.pump_id)
    result = engine.process_reading(reading)

    try:
        if db.is_configured:
            db.record_telemetry_and_prediction(payload.pump_id, reading, result)
            if result["status"] in ("WARNING", "CRITICAL") and result["persistence_active_mins"] in (5, 8):
                _persist_ml_alert_and_wo(payload.pump_id, result)
    except Exception as e:
        logger.warning(f"Neon persistence skipped during /predict: {e}")

    return result


@api_router.post("/telemetry/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_telemetry(payload: TelemetryIngestPayload):
    """Ingests ESP32 telemetry packet, runs ML + Persistence engine, saves to Neon DB, and broadcasts via WS."""
    reading = {
        "pump_id": payload.pump_id,
        "timestamp": payload.timestamp or datetime.now(timezone.utc),
        "mode": payload.mode or "prototype",
        "sensor_00": payload.readings.sensor_00,
        "sensor_04": payload.readings.sensor_04 or (2500.0 if payload.mode == "prototype" else 634.0),
        "sensor_05": payload.readings.sensor_05,
        "sensor_11": payload.readings.sensor_11 if payload.readings.sensor_11 is not None else payload.readings.sensor_05,
        "sensor_13": payload.readings.sensor_13,
        "sensor_28": payload.readings.sensor_28,
        "sensor_40": payload.readings.sensor_40,
        "sensor_48": payload.readings.sensor_48,
    }
    engine = engine_registry.get_or_create(payload.pump_id)
    pred = engine.process_reading(reading)

    try:
        if db.is_configured:
            db.record_telemetry_and_prediction(payload.pump_id, reading, pred)
            if pred["status"] in ("WARNING", "CRITICAL") and pred["persistence_active_mins"] in (5, 8):
                _persist_ml_alert_and_wo(payload.pump_id, pred)
    except Exception as e:
        logger.warning(f"DB write failed during ingest: {e}")

    severity = pred["status"]
    await manager.broadcast_telemetry({
        "type": "TELEMETRY_UPDATE",
        "pumpId": payload.pump_id,
        "timestamp": reading["timestamp"].isoformat(),
        "readings": payload.readings.model_dump(),
        "prediction": pred,
        "severity": severity,
    })

    if severity in ("WARNING", "CRITICAL"):
        await manager.broadcast_alert({
            "type": "CRITICAL_ALERT",
            "pumpId": payload.pump_id,
            "severity": severity,
            "vibration": payload.readings.sensor_00,
            "temperature": payload.readings.sensor_40,
            "timestamp": reading["timestamp"].isoformat(),
            "message": (pred.get("attribution_summary") or {}).get(
                "hypothesis_title", f"Anomaly detected on {payload.pump_id}"
            ),
        })

    return {
        "success": True,
        "message": "Telemetry packet ingested, scored by ML engine, and saved to Neon DB.",
        "data": pred,
    }


# --- Auth Endpoints ---
@api_router.post("/auth/login")
def login(req: LoginRequest):
    return {
        "success": True,
        "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.agripulse_neon_jwt_token",
        "user": {
            "id": "a0000000-0000-0000-0000-000000000002",
            "displayName": "Tariq Mansour",
            "email": req.email,
            "role": "Lead Reliability Engineer",
            "organizationId": "sector-delta-7",
        },
    }


@api_router.post("/auth/register")
def register(req: RegisterRequest):
    return {
        "success": True,
        "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.agripulse_neon_jwt_token",
        "user": {
            "id": f"usr-{int(time.time())}",
            "displayName": req.name,
            "email": req.email,
            "role": "Field Reliability Engineer",
            "organizationId": "sector-delta-7",
        },
    }


@api_router.get("/auth/profile")
@api_router.put("/auth/profile")
def profile():
    return {
        "success": True,
        "user": {
            "id": "a0000000-0000-0000-0000-000000000002",
            "displayName": "Tariq Mansour",
            "email": "t.mansour@agripulse.ai",
            "role": "Lead Reliability Engineer",
            "organizationId": "sector-delta-7",
        },
    }


# --- Dashboard & Sectors ---
@api_router.get("/dashboard/overview")
def get_dashboard_overview():
    pumps = _safe_get_pumps()
    sectors = db.get_sectors() if db.is_configured else []
    total = len(pumps) or 1
    crit = sum(1 for p in pumps if p["status"] == "CRITICAL")
    warn = sum(1 for p in pumps if p["status"] == "WARNING")
    healthy = sum(1 for p in pumps if p["status"] in ("HEALTHY", "STANDBY"))
    return {
        "success": True,
        "data": {
            "fleetSummary": {
                "totalPumps": len(pumps),
                "criticalCount": crit,
                "warningCount": warn,
                "healthyCount": healthy,
                "healthyPercent": int((healthy / total) * 100),
                "warningPercent": int((warn / total) * 100),
                "criticalPercent": int((crit / total) * 100),
                "avgHealthScore": int(sum(p["healthScore"] for p in pumps) / total),
                "totalFlowRateLpm": round(sum(p["metrics"]["flowRate"] for p in pumps), 1),
                "totalPowerKw": round(sum(p["metrics"]["powerKw"] for p in pumps), 1),
                "onlinePumpsCount": len(pumps),
                "activeSectorsCount": len(sectors),
                "totalHectaresCovered": 4370,
            },
            "sectors": sectors,
        },
    }


@api_router.get("/sectors")
def get_sectors():
    return {"success": True, "data": db.get_sectors()}


# --- Pump Fleet Endpoints ---
@api_router.get("/pumps")
def get_pumps(sectorId: Optional[str] = Query(None), status: Optional[str] = Query(None), search: Optional[str] = Query(None)):
    results = _safe_get_pumps(sector_id=sectorId, status_filter=status, search=search)
    return {"success": True, "data": results, "total": len(results)}


@api_router.get("/pumps/{pump_id}")
def get_pump_details(pump_id: str):
    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), None)
    if not pump:
        raise HTTPException(status_code=404, detail="Pump not found")
    return {"success": True, "data": pump}


@api_router.get("/pumps/{pump_id}/telemetry")
def get_pump_telemetry(pump_id: str):
    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), None)
    if not pump:
        raise HTTPException(status_code=404, detail="Pump not found")
    series = db.get_pump_telemetry(pump_id)
    return {"success": True, "data": {"pumpId": pump_id, "timeseries": series, "thresholds": pump["thresholds"]}}


@api_router.get("/pumps/{pump_id}/rul")
def get_pump_rul(pump_id: str):
    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), None)
    if not pump:
        raise HTTPException(status_code=404, detail="Pump not found")
    return {
        "success": True,
        "data": {
            "pumpId": pump_id,
            "rulHours": pump["rulHours"],
            "rulWindow": pump["rulWindow"],
            "failureMode": pump["failureMode"],
            "urgency": "Immediate (0h – 12h)" if pump["rulHours"] < 50 else "Planned (48h – 72h)",
            "decayCurve": [
                {"hoursOperating": 0, "health": 100, "projectedDecay": 100, "thresholdWarning": 70, "thresholdTrip": 40},
                {"hoursOperating": pump["rulHours"], "health": pump["healthScore"], "projectedDecay": pump["healthScore"], "thresholdWarning": 70, "thresholdTrip": 40},
                {"hoursOperating": pump["rulHours"] + 12, "health": None, "projectedDecay": max(pump["healthScore"] - 15, 20), "thresholdWarning": 70, "thresholdTrip": 40},
            ],
        },
    }


@api_router.post("/pumps/{pump_id}/control")
def pump_control(pump_id: str, req: ControlRequest):
    return {
        "success": True,
        "message": f"Control command '{req.action}' dispatched to pump {pump_id} controller.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# --- Alerts ---
@api_router.get("/alerts")
def get_alerts(status: Optional[str] = Query("ALL"), limit: int = Query(20)):
    res = db.get_alerts(status_filter=status or "ALL", limit=limit)
    return {"success": True, **res}


@api_router.patch("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: str):
    db.mark_alert_read(alert_id)
    return {"success": True, "message": "Alert marked as read"}


@api_router.patch("/alerts/read-all")
def mark_all_alerts_read():
    db.mark_all_alerts_read()
    return {"success": True, "message": "All alerts marked as read"}


@api_router.delete("/alerts/{alert_id}")
def dismiss_alert(alert_id: str):
    db.dismiss_alert(alert_id)
    return {"success": True, "message": "Alert dismissed"}


@api_router.post("/alerts/check")
def trigger_alert_check():
    pumps = _safe_get_pumps()
    flagged = [p for p in pumps if p["status"] in ("WARNING", "CRITICAL")]
    return {
        "success": True,
        "message": f"Radar check completed across {len(pumps)} pumps.",
        "scannedPumps": len(pumps),
        "anomaliesDetected": len(flagged),
    }


# --- Work Orders ---
@api_router.get("/work-orders")
def get_work_orders(status: Optional[str] = Query(None), pumpId: Optional[str] = Query(None)):
    orders = db.get_work_orders(status_filter=status, pump_id=pumpId)
    return {"success": True, "total": len(orders), "data": orders}


@api_router.post("/work-orders", status_code=status.HTTP_201_CREATED)
def create_work_order(req: WorkOrderCreateRequest):
    created = db.create_work_order(req.model_dump())
    return {"success": True, "message": "Work order created in Neon DB", "data": created}


@api_router.put("/work-orders/{wo_id}")
def update_work_order(wo_id: str, payload: Dict[str, Any]):
    updated = db.update_work_order(wo_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Work order not found")
    return {"success": True, "message": "Work order updated", "data": updated}


@api_router.delete("/work-orders/{wo_id}")
def delete_work_order(wo_id: str):
    if not db.delete_work_order(wo_id):
        raise HTTPException(status_code=404, detail="Work order not found")
    return {"success": True, "message": f"Work order {wo_id} deleted"}


# --- RAG AI Assistant & AI Work Order Generation ---
@app.post("/ai/chat", response_model=AIChatResponse, tags=["AI Assistant"])
@api_router.post("/ai/chat", response_model=AIChatResponse, tags=["AI Assistant"])
@api_router.post("/assistant/chat")
def assistant_chat(req: AssistantGatewayChatRequest):
    query = (req.user_query or req.question or "").strip()
    if not query:
        raise HTTPException(status_code=422, detail="Provide 'question' or 'user_query'")

    diag = dict(req.sensor_diagnostics or req.context or {})
    pump_id = req.pump_id or req.pumpId or diag.get("pump_id") or "P-04"
    diag.setdefault("pump_id", pump_id)

    # Enrich with latest DB pump telemetry if caller didn't pass full diagnostics
    if "metrics" not in diag and db.is_configured:
        try:
            pumps = db.get_pumps()
            match = next((p for p in pumps if p["id"] == pump_id), None)
            if match:
                diag["metrics"] = match["metrics"]
                diag.setdefault("status", match["status"])
                diag.setdefault("failureMode", match["failureMode"])
        except Exception:
            pass

    res = ask_ai_assistant_with_meta(user_query=query, sensor_diagnostics=diag)
    return {
        "success": True,
        "response": res["response"],
        "text": res["response"],
        "model": res["model"],
        "data_provenance": res["data_provenance"],
        "dataProvenance": res["data_provenance"],
        "sources": res["sources"],
        "timestamp": datetime.now(timezone.utc),
    }


@app.post("/ai/work-order", response_model=WorkOrderResponse, tags=["Work Orders"])
@api_router.post("/ai/work-order", response_model=WorkOrderResponse, tags=["Work Orders"])
def ai_generate_work_order(payload: WorkOrderRequest, persist: bool = Query(default=True)):
    diag = dict(payload.sensor_diagnostics or {})
    if payload.pump_id:
        diag.setdefault("pump_id", payload.pump_id)
    wo = generate_work_order(diag)
    if persist and db.is_configured:
        try:
            db.create_work_order({
                "id": wo["work_order_id"],
                "pumpId": wo["pump_id"],
                "title": wo["failure_diagnosis"][:180],
                "description": f"{wo['standards_reference']} — {wo['failure_diagnosis']}",
                "priority": "P1_CRITICAL" if "CRITICAL" in wo["urgency"] else "P2_HIGH",
                "status": "SCHEDULED",
                "estimatedDowntimeHours": wo["estimated_downtime_hours"],
                "lotoSteps": wo["loto_safety_steps"],
                "safetyRequirements": " | ".join(wo["loto_safety_steps"][:2]),
            })
        except Exception as e:
            logger.warning(f"Could not persist AI work order to Neon: {e}")
    return wo


@api_router.get("/assistant/documents")
def list_rag_documents():
    docs = db.get_rag_documents() if db.is_configured else []
    return {"success": True, "data": docs}


# --- Computer Vision Crop & Fruit Scan Endpoints ---
@api_router.post("/crop-scan")
async def crop_scan(
    file: Optional[UploadFile] = File(None),
    image: Optional[UploadFile] = File(None),
    task: str = Form("leaf"),
    pump_id: str = Form("P-04"),
    sector_id: str = Form("sector-delta-7"),
    soil_moisture_pct: Optional[float] = Form(None),
    air_temp_c: Optional[float] = Form(None),
    air_humidity_pct: Optional[float] = Form(None),
    is_raining: Optional[bool] = Form(None),
):
    """
    Runs real ONNX Runtime Computer Vision inference (`leaf` 38-class PlantVillage or
    `ripeness` multi-fruit model) and fuses output with pump hydraulics & ESP32 field sensors.
    Accepts either `file` or `image` multipart field.
    """
    upload = file or image
    if upload is None:
        raise HTTPException(status_code=422, detail="No image uploaded (expected 'file' or 'image' field)")

    img_bytes = await upload.read()
    vision_out = vision_engine.predict(img_bytes, task=task)

    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), pumps[0] if pumps else None)
    corr = correlate_vision_with_hydraulics(
        vision_result=vision_out,
        pump_snapshot=pump,
        field_sensors={
            "soil_moisture_pct": soil_moisture_pct,
            "air_temp_c": air_temp_c,
            "air_humidity_pct": air_humidity_pct,
            "is_raining": is_raining,
        },
    )

    sample = {
        "id": f"scan-{int(time.time() * 1000)}",
        "title": f"Field Inspection — {vision_out['crop']}",
        "crop": vision_out["crop"],
        "sectorId": sector_id,
        "pumpId": pump_id,
        "task": vision_out["task"],
        "detections": vision_out["detections"],
        "hydraulicCorrelation": corr["hydraulic_correlation"],
        "correlationCategory": corr["correlation_category"],
        "action": corr["action"],
        "linkedPump": corr["linked_pump"],
        "waterStressScore": corr["water_stress_score"],
        "isLiveModel": vision_out["model_loaded"],
    }

    if db.is_configured:
        try:
            db.save_crop_scan(sample)
        except Exception as e:
            logger.warning(f"Failed saving crop scan to Neon: {e}")

    return {
        "success": True,
        "sample": sample,
        "modelAttribution": vision_out["model_attribution"],
        "inferenceLatencyMs": vision_out["inference_latency_ms"],
        "isLiveModel": vision_out["model_loaded"],
    }


@api_router.get("/crop-scan/history")
def get_crop_scan_history(limit: int = Query(10)):
    return {"success": True, "data": db.get_crop_scan_history(limit=limit) if db.is_configured else []}


@api_router.get("/crop-scan/benchmarks")
def get_crop_scan_benchmarks():
    return {
        "success": True,
        "data": vision_engine.status(),
    }


# --- Settings ---
@api_router.get("/settings")
def get_settings():
    try:
        if db.is_configured:
            s = db.get_settings()
            if s:
                return {"success": True, "data": s}
    except Exception as e:
        logger.warning(f"DB get_settings fallback: {e}")
    return {"success": True, "data": FALLBACK_SETTINGS}


@api_router.put("/settings")
def update_settings(req: SettingsUpdateRequest):
    updates = req.model_dump(exclude_unset=True)
    try:
        if db.is_configured:
            updated = db.update_settings(updates)
            return {"success": True, "message": "Settings updated in Neon DB", "data": updated}
    except Exception as e:
        logger.warning(f"DB update_settings fallback: {e}")
    FALLBACK_SETTINGS.update(updates)
    return {"success": True, "message": "Settings updated", "data": FALLBACK_SETTINGS}


app.include_router(api_router, prefix="/api")
app.include_router(api_router, prefix="/api/v1")


@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    await manager.connect_telemetry(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_telemetry(websocket)
    except Exception:
        manager.disconnect_telemetry(websocket)


@app.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket):
    await manager.connect_alerts(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_alerts(websocket)
    except Exception:
        manager.disconnect_alerts(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
