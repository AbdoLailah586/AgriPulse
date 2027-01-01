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

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

from backend.database.db import db
from backend.monitoring import (
    format_plain_arabic_alert,
    record_operational_alert,
    resolve_whatsapp_config,
    send_whatsapp_via_pro,
)
from backend.security import (
    can_access_section,
    generate_totp_secret,
    is_full_admin,
    is_operator,
    safe_token_matches,
    sanitize_customizations_for_public,
    totp_otpauth_uri,
    validate_password_strength,
    validate_uploaded_image,
    verify_google_id_token,
    verify_totp_code,
)
from cv.correlator import correlate_vision_with_hydraulics
from cv.inference import vision_engine
from ml.src.ml_config import CRITICAL_THRESHOLD, MODEL_CONFIG, WARNING_THRESHOLD
from ml.src.ml_schemas import (
    AIChatRequest,
    AIChatResponse,
    PredictionOutput,
    RULPredictionOutput,
    SensorReadingInput,
    WorkOrderRequest,
    WorkOrderResponse,
)
from ml.src.machine_rul import rul_registry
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
        try:
            db.ensure_schema_bootstrapped()
            logger.info("Neon PostgreSQL schema & clean baseline verified.")
        except Exception as e:
            logger.warning(f"Schema bootstrap check warning: {e}")
    else:
        logger.warning("Neon PostgreSQL unreachable — running with in-memory fallback.")
    yield
    logger.info("AgriPulse Unified Gateway shutting down.")


AUTH_SECRET = (os.getenv("AUTH_SECRET") or "").strip() or hashlib.sha256(
    (os.getenv("DATABASE_URL") or secrets.token_hex(32)).encode("utf-8")
).hexdigest()
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", str(24 * 3600)))
TOTP_CHALLENGE_TTL_SECONDS = 300


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(txt: str) -> bytes:
    pad = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode(txt + pad)


def create_access_token(user: Dict[str, Any], purpose: str = "session", ttl_seconds: Optional[int] = None) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    ttl = ttl_seconds if ttl_seconds is not None else TOKEN_TTL_SECONDS
    payload_dict = {
        "sub": user["id"],
        "email": user["email"],
        "role": user.get("role", "RELIABILITY_ENGINEER"),
        "tv": int(user.get("tokenVersion") or 1),
        "purpose": purpose,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl,
    }
    payload = _b64url_encode(json.dumps(payload_dict, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str, expected_purpose: str = "session") -> Optional[Dict[str, Any]]:
    try:
        parts = (token or "").strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(AUTH_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url_decode(sig_b64), expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if str(payload.get("purpose") or "session") != expected_purpose:
            return None
        return payload
    except Exception:
        return None


def get_current_user_optional(authorization: Optional[str] = Header(default=None)) -> Optional[Dict[str, Any]]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_access_token(token, expected_purpose="session")
    if not claims or not claims.get("sub"):
        return None
    if db.is_configured:
        try:
            user = db.get_user_by_id(claims["sub"])
            if not user or not user.get("isActive", True):
                return None
            # Reject revoked tokens whenever password changed or logout-all was triggered
            if int(user.get("tokenVersion") or 1) != int(claims.get("tv") or 1):
                return None
            return user
        except Exception as e:
            logger.warning(f"Auth lookup failed: {e}")
    return {
        "id": claims["sub"],
        "email": claims.get("email", ""),
        "role": claims.get("role", "VIEWER"),
        "tokenVersion": int(claims.get("tv") or 1),
        "isActive": True,
    }


def require_current_user(user: Optional[Dict[str, Any]] = Depends(get_current_user_optional)) -> Dict[str, Any]:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def require_operator(user: Dict[str, Any] = Depends(require_current_user)) -> Dict[str, Any]:
    if not is_operator(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator privileges required.")
    return user


def require_admin(user: Dict[str, Any] = Depends(require_current_user)) -> Dict[str, Any]:
    if is_full_admin(user):
        return user
    perms = user.get("permissions") or {}
    if perms.get("canAccessAdmin"):
        return user
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required.")


def require_full_admin(user: Dict[str, Any] = Depends(require_current_user)) -> Dict[str, Any]:
    if not is_full_admin(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Full administrator privileges required.")
    return user


def require_admin_section(section: str):
    def _checker(user: Dict[str, Any] = Depends(require_current_user)) -> Dict[str, Any]:
        if not can_access_section(user, section):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Permission required for section '{section}'.")
        return user
    return _checker


def _verify_cron_bearer(authorization: Optional[str]) -> None:
    expected = (os.getenv("CRON_SECRET") or "").strip()
    if not expected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Watchdog secret not configured.")
    provided = ""
    if authorization and authorization.lower().startswith("bearer "):
        provided = authorization.split(" ", 1)[1].strip()
    if not safe_token_matches(provided, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid watchdog bearer token.")


def _extract_client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for") or request.headers.get("cf-connecting-ip") or ""
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def _resolve_allowed_origins() -> List[str]:
    raw_env = os.getenv("ALLOWED_CORS_ORIGINS", "")
    defaults = [
        "https://agripulse-2026.vercel.app",
        "https://agripulse-production-b71c44e1.up.railway.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    out = list(defaults)
    for item in raw_env.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned != "*" and cleaned not in out:
            out.append(cleaned)
    return out


app = FastAPI(
    title="AgriPulse Unified API Gateway",
    description="Predictive Maintenance ML, Cognitive RAG Diagnostics, and Computer Vision Gateway for Smart Irrigation.",
    version="3.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_resolve_allowed_origins(),
    allow_origin_regex=r"^https://agri-?pulse[a-z0-9-]*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Device-Key", "X-Requested-With", "Accept"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
    path = request.url.path or ""
    if any(seg in path for seg in ("/auth", "/admin", "/system")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled gateway exception on {request.url.path}: {type(exc).__name__}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"success": False, "detail": "An unexpected server error occurred. Please try again safely."},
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
    # Track B ESP32 Field Environmental Sensors (shared with CV Agro-Hydraulic Correlator)
    soil_moisture_pct: Optional[float] = Field(None, description="Capacitive Soil Moisture v1.2 (%)")
    air_temp_c: Optional[float] = Field(None, description="DHT22 Air Temperature (°C)")
    air_humidity_pct: Optional[float] = Field(None, description="DHT22 Relative Humidity (%)")
    is_raining: Optional[bool] = Field(None, description="Raindrop Module State")


class TelemetryIngestPayload(BaseModel):
    pump_id: str = Field(..., example="P-04")
    device_id: Optional[str] = Field(default=None, description="Hardware MAC / unique MCU identifier")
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
    consentAnalytics: Optional[bool] = False
    consentMarketing: Optional[bool] = False
    consentAiTraining: Optional[bool] = False
    birthConfirmed: Optional[bool] = True


class GoogleAuthRequest(BaseModel):
    credential: str


class TotpVerifyRequest(BaseModel):
    code: str
    challengeToken: Optional[str] = None


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirmRequest(BaseModel):
    token: str
    newPassword: str


class ConsentsUpdateRequest(BaseModel):
    consentAnalytics: Optional[bool] = None
    consentMarketing: Optional[bool] = None
    consentAiTraining: Optional[bool] = None
    birthConfirmed: Optional[bool] = None


class ClientErrorReportRequest(BaseModel):
    kind: str = "error"
    path: str = "/"
    message: str = ""
    lcpMs: Optional[float] = None
    isHidden: Optional[bool] = False
    stackSummary: Optional[str] = None


class BreachReportRequest(BaseModel):
    reporterEmail: str
    reporterName: Optional[str] = ""
    category: str = "suspected_leak"
    description: str
    affectedScope: Optional[str] = ""


class BreachReportUpdateRequest(BaseModel):
    status: str
    adminNotes: Optional[str] = ""


class WhatsAppConfigUpdateRequest(BaseModel):
    url: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = None
    adminPhone: Optional[str] = None
    enabled: Optional[bool] = None
    autoAlertCritical: Optional[bool] = None
    autoAlertSecurity: Optional[bool] = None


class WhatsAppTestRequest(BaseModel):
    to: Optional[str] = None
    message: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    displayName: Optional[str] = None
    phone: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None
    consentAnalytics: Optional[bool] = None
    consentMarketing: Optional[bool] = None
    consentAiTraining: Optional[bool] = None
    birthConfirmed: Optional[bool] = None


class VisitorTrackRequest(BaseModel):
    visitor_cookie_id: str
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    event_type: Optional[str] = "pageview"
    page_path: str = "/"
    page_title: Optional[str] = ""
    duration_seconds: Optional[float] = 0.0
    referrer: Optional[str] = ""
    referrer_url: Optional[str] = ""
    landing_url: Optional[str] = ""
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    utm_term: Optional[str] = None
    utm_content: Optional[str] = None
    screen_resolution: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    cookie_consent: Optional[str] = None
    cookie_consent_status: Optional[str] = None
    cookies: Optional[Dict[str, Any]] = None
    action_name: Optional[str] = None
    action_meta: Optional[Dict[str, Any]] = None
    action_metadata: Optional[Dict[str, Any]] = None


class AdminCreateUserRequest(BaseModel):
    fullName: str
    email: str
    password: str
    role: str = "RELIABILITY_ENGINEER"
    planTier: str = "FREE"
    billingStatus: str = "ACTIVE"
    monthlyPriceUsd: float = 0.0
    permissions: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None


class AdminUpdateUserRequest(BaseModel):
    fullName: Optional[str] = None
    role: Optional[str] = None
    isActive: Optional[bool] = None
    planTier: Optional[str] = None
    billingStatus: Optional[str] = None
    monthlyPriceUsd: Optional[float] = None
    nextBillingDate: Optional[str] = None
    permissions: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    newPassword: Optional[str] = None


class AdminBillingRequest(BaseModel):
    userId: str
    amountUsd: float
    planTier: Optional[str] = "PRO"
    paymentMethod: Optional[str] = "CARD"
    status: Optional[str] = "PAID"
    referenceCode: Optional[str] = None
    notes: Optional[str] = None


class AdminCustomizationsRequest(BaseModel):
    siteTitle: Optional[str] = None
    siteTagline: Optional[str] = None
    primaryColor: Optional[str] = None
    accentColor: Optional[str] = None
    bannerEnabled: Optional[bool] = None
    bannerText: Optional[str] = None
    bannerType: Optional[str] = None
    maintenanceMode: Optional[bool] = None
    allowPublicSignup: Optional[bool] = None
    showDemoLogin: Optional[bool] = None
    enableCookieTracker: Optional[bool] = None
    cookieBannerEnabled: Optional[bool] = None
    cookieBannerText: Optional[str] = None
    enableAICopilot: Optional[bool] = None
    enableFieldVision: Optional[bool] = None
    enableWorkOrders: Optional[bool] = None
    enableLiveControls: Optional[bool] = None
    defaultLanguage: Optional[str] = None
    supportEmail: Optional[str] = None
    footerText: Optional[str] = None
    customConfig: Optional[Dict[str, Any]] = None


class AdminNavItemRequest(BaseModel):
    titleEn: Optional[str] = None
    titleAr: Optional[str] = None
    isVisible: Optional[bool] = None
    sortOrder: Optional[int] = None


class AdminPurgeRequest(BaseModel):
    scope: str = Field(..., description="telemetry | alerts | work_orders | crop_scans | visitors | all_operational")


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

# Shared latest Track B field environmental readings (ESP32 Soil / DHT22 / Raindrop)
_latest_field_env: Dict[str, Dict[str, Any]] = {}


def _record_field_env_if_present(pump_id: str, data: Dict[str, Any]) -> None:
    env = {}
    for key in ("soil_moisture_pct", "air_temp_c", "air_humidity_pct", "is_raining"):
        if data.get(key) is not None:
            env[key] = data[key]
    if env:
        env["recorded_at"] = datetime.now(timezone.utc).isoformat()
        env["pump_id"] = pump_id
        _latest_field_env[pump_id] = {**_latest_field_env.get(pump_id, {}), **env}
        _latest_field_env["__default__"] = {**_latest_field_env.get("__default__", {}), **env}


def _get_latest_field_env(pump_id: str) -> Dict[str, Any]:
    if pump_id in _latest_field_env:
        return dict(_latest_field_env[pump_id])
    if "__default__" in _latest_field_env:
        return dict(_latest_field_env["__default__"])
    return {}


def _enrich_diagnostics_cross_domain(pump_id: str, diag: Dict[str, Any]) -> Dict[str, Any]:
    """Enriches ML/RAG diagnostic payload with Model 3 RUL, ESP32 field sensors, and latest CV scan."""
    enriched = dict(diag)
    enriched.setdefault("pump_id", pump_id)

    # 1. Enrich from live Engine / Model 3 RUL
    engine = engine_registry.engines.get(pump_id)
    if engine is not None and engine.buffer:
        rul_data = engine.compute_hybrid_rul(daily_hours=8.0)
        enriched.setdefault("rul_hours", rul_data["rul_hours"])
        enriched.setdefault("rul_p10_conservative_hours", rul_data["rul_p10_conservative_hours"])
        enriched.setdefault("bottleneck_subsystem", rul_data["bottleneck_subsystem_name"])
        enriched.setdefault("maintenance_urgency", rul_data["maintenance_urgency"])

    # 2. Enrich from Neon DB pumps + latest CV crop scan
    if db.is_configured:
        try:
            pumps = db.get_pumps()
            match = next((p for p in pumps if p["id"] == pump_id), None)
            if match:
                enriched.setdefault("metrics", match["metrics"])
                enriched.setdefault("status", match["status"])
                enriched.setdefault("failureMode", match["failureMode"])
                enriched.setdefault("rul_hours", match.get("rulHours"))
            scans = db.get_crop_scan_history(limit=5)
            pump_scan = next((s for s in scans if s.get("pumpId") == pump_id), scans[0] if scans else None)
            if pump_scan:
                enriched["latest_crop_scan"] = {
                    "id": pump_scan.get("id"),
                    "diagnosis": pump_scan.get("primaryDiagnosis"),
                    "severity": pump_scan.get("severity"),
                    "correlation": (pump_scan.get("details") or {}).get("correlationCategory"),
                    "action": (pump_scan.get("details") or {}).get("action"),
                }
        except Exception:
            pass

    # 3. Enrich from latest ESP32 environmental sensors
    env = _get_latest_field_env(pump_id)
    if env:
        enriched["field_environment"] = env

    return enriched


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
    _record_field_env_if_present(payload.pump_id, reading)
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


@app.post("/rul", response_model=RULPredictionOutput, tags=["RUL"])
@api_router.post("/rul", response_model=RULPredictionOutput, tags=["RUL"])
def predict_hybrid_rul(
    payload: SensorReadingInput,
    daily_hours: float = Query(default=8.0, ge=0.5, le=24.0, description="Operating hours per calendar day"),
    hydrate_if_cold: bool = Query(default=False, description="Auto-hydrate shared causal buffer if cold-started"),
):
    """
    Model 3 — Hybrid Physics-Informed Remaining Useful Life (RUL).
    Shares the exact 61-min causal buffer with /predict and /telemetry/ingest, computes
    per-subsystem Weibull degradation acceleration (bearing, coupling, hydraulic, motor, thermal),
    P10/P50/P90 bounds, bottleneck subsystem, and persists results to Neon PostgreSQL.
    """
    reading = _normalize_reading_dict(payload)
    _record_field_env_if_present(payload.pump_id, reading)
    if hydrate_if_cold:
        _hydrate_engine_if_needed(payload.pump_id, reading, auto_hydrate=True)

    engine = engine_registry.get_or_create(payload.pump_id)
    rul_out = engine.compute_hybrid_rul(reading=reading, daily_hours=daily_hours)
    pred = engine.last_prediction

    try:
        if db.is_configured and pred is not None:
            merged_pred = dict(pred)
            merged_pred["rul_hours"] = max(1, int(round(rul_out["rul_hours"])))
            merged_pred["rul_window"] = (
                f"{int(round(rul_out['rul_p10_conservative_hours']))}h – "
                f"{int(round(rul_out['rul_p90_optimistic_hours']))}h (P10–P90)"
            )
            db.record_telemetry_and_prediction(payload.pump_id, reading, merged_pred)
            if pred["status"] in ("WARNING", "CRITICAL") and pred["persistence_active_mins"] in (5, 8):
                _persist_ml_alert_and_wo(payload.pump_id, pred)
    except Exception as e:
        logger.warning(f"Neon persistence skipped during /rul: {e}")

    return rul_out


@api_router.post("/telemetry/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_telemetry(payload: TelemetryIngestPayload, request: Request):
    """Ingests ESP32 telemetry packet (Track A + Track B), runs ML + Model 3 RUL, saves to Neon DB, and broadcasts via WS."""
    ip = _extract_client_ip(request)
    expected_device_key = (os.getenv("DEVICE_INGEST_KEY") or "").strip()
    if expected_device_key:
        provided_key = request.headers.get("x-device-key") or ""
        if not safe_token_matches(provided_key, expected_device_key):
            record_operational_alert(
                db,
                source="security.invalidToken",
                severity="critical",
                title="Invalid ESP32 Device Key",
                summary_ar="تم رصد محاولة إرسال قراءات بمفتاح جهاز غير صالح وتم رفضها.",
                dedupe_key=f"devkey:{ip}",
                dedupe_window_seconds=3600,
                notify_admin=True,
            )
            raise HTTPException(status_code=401, detail="Invalid device ingestion key.")

    gate = db.check_and_bump_rate_limit(f"ingest:{ip}", max_hits=180, window_seconds=60, block_seconds=120)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Telemetry rate limit exceeded.")
    reading = {
        "pump_id": payload.pump_id,
        "timestamp": payload.timestamp or datetime.now(timezone.utc),
        "mode": payload.mode or "prototype",
        "sensor_00": payload.readings.sensor_00,
        "sensor_04": payload.readings.sensor_04 if payload.readings.sensor_04 is not None else (2500.0 if (payload.mode or "prototype") == "prototype" else 634.0),
        "sensor_05": payload.readings.sensor_05,
        "sensor_11": payload.readings.sensor_11 if payload.readings.sensor_11 is not None else payload.readings.sensor_05,
        "sensor_13": payload.readings.sensor_13,
        "sensor_28": payload.readings.sensor_28,
        "sensor_40": payload.readings.sensor_40,
        "sensor_48": payload.readings.sensor_48,
        "soil_moisture_pct": payload.readings.soil_moisture_pct,
        "air_temp_c": payload.readings.air_temp_c,
        "air_humidity_pct": payload.readings.air_humidity_pct,
        "is_raining": payload.readings.is_raining,
    }
    _record_field_env_if_present(payload.pump_id, reading)
    engine = engine_registry.get_or_create(payload.pump_id)
    pred = engine.process_reading(reading)
    rul_out = engine.compute_hybrid_rul(reading=None, daily_hours=8.0)

    device_meta = {
        "device_id": payload.device_id or f"esp32-{payload.pump_id}",
        "firmware_version": payload.firmware_version,
        "rssi": payload.rssi,
        "ip": _extract_client_ip(request),
    }

    try:
        if db.is_configured:
            merged_pred = dict(pred)
            merged_pred["rul_hours"] = max(1, int(round(rul_out["rul_hours"])))
            merged_pred["rul_window"] = (
                f"{int(round(rul_out['rul_p10_conservative_hours']))}h – "
                f"{int(round(rul_out['rul_p90_optimistic_hours']))}h (P10–P90)"
            )
            db.record_telemetry_and_prediction(payload.pump_id, reading, merged_pred, device_meta=device_meta)
            if pred["status"] in ("WARNING", "CRITICAL") and pred["persistence_active_mins"] in (5, 8):
                _persist_ml_alert_and_wo(payload.pump_id, pred)
    except Exception as e:
        logger.warning(f"DB write failed during ingest: {e}")

    severity = pred["status"]
    await manager.broadcast_telemetry({
        "type": "TELEMETRY_UPDATE",
        "pumpId": payload.pump_id,
        "deviceId": device_meta["device_id"],
        "rssi": payload.rssi,
        "firmwareVersion": payload.firmware_version,
        "timestamp": reading["timestamp"].isoformat(),
        "readings": payload.readings.model_dump(),
        "fieldEnvironment": _get_latest_field_env(payload.pump_id),
        "prediction": pred,
        "rul": rul_out,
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
        "message": "Telemetry packet ingested, scored by ML + Model 3 RUL engine, and saved to Neon DB.",
        "data": pred,
        "rul": rul_out,
    }


# --- Auth Endpoints (Neon PostgreSQL + HMAC Token Auth + Google OAuth + TOTP 2FA + DSAR) ---
@api_router.post("/auth/login")
def login(req: LoginRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required for authentication.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"login:{ip}:{(req.email or '').strip().lower()}", max_hits=10, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        record_operational_alert(
            db,
            source="auth.bruteForceBlocked",
            severity="error",
            title="Brute-force Login Protection Triggered",
            summary_ar=f"تم إيقاف محاولات تسجيل دخول متكررة من نفس المصدر لمدة 15 دقيقة.",
            dedupe_key=f"bf-login:{ip}",
            dedupe_window_seconds=1800,
            notify_admin=True,
        )
        raise HTTPException(status_code=429, detail="Too many login attempts. Please wait 15 minutes before retrying.")

    try:
        user = db.authenticate_user(req.email, req.password)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if user.get("totpEnabled"):
        challenge = create_access_token(user, purpose="totp_challenge", ttl_seconds=TOTP_CHALLENGE_TTL_SECONDS)
        return {"success": False, "requiresTotp": True, "code": "TOTP_REQUIRED", "challengeToken": challenge}

    token = create_access_token(user)
    db.write_audit_log(user["id"], "USER_LOGIN", "users", user["id"], {"email": user["email"], "ip": ip})
    return {"success": True, "token": token, "user": user}


@api_router.post("/auth/google")
def login_with_google(req: GoogleAuthRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required for Google Sign-In.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"google-auth:{ip}", max_hits=20, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many Google authentication requests.")
    try:
        identity = verify_google_id_token(req.credential)
        user = db.authenticate_or_create_google_user(
            google_sub=identity["google_sub"],
            email=identity["email"],
            full_name=identity["name"],
            avatar_url=identity["avatar"],
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    if user.get("totpEnabled"):
        challenge = create_access_token(user, purpose="totp_challenge", ttl_seconds=TOTP_CHALLENGE_TTL_SECONDS)
        return {"success": False, "requiresTotp": True, "code": "TOTP_REQUIRED", "challengeToken": challenge}

    token = create_access_token(user)
    db.write_audit_log(user["id"], "USER_GOOGLE_LOGIN", "users", user["id"], {"email": user["email"], "ip": ip})
    return {"success": True, "token": token, "user": user}


@api_router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required for registration.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"register:{ip}", max_hits=8, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many registration attempts. Please try later.")
    try:
        cfg = db.get_site_customizations()
        if not cfg.get("allowPublicSignup", True):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Public registration is disabled by administrator.")
    except HTTPException:
        raise
    except Exception:
        pass
    pw_error = validate_password_strength(req.password)
    if pw_error:
        raise HTTPException(status_code=422, detail=pw_error)
    try:
        user = db.register_user(name=req.name.strip(), email=req.email, password=req.password, role_name="RELIABILITY_ENGINEER")
        if any([req.consentAnalytics, req.consentMarketing, req.consentAiTraining, req.birthConfirmed is not None]):
            user = db.update_user_profile(user["id"], {
                "consentAnalytics": bool(req.consentAnalytics),
                "consentMarketing": bool(req.consentMarketing),
                "consentAiTraining": bool(req.consentAiTraining),
                "birthConfirmed": True if req.birthConfirmed is None else bool(req.birthConfirmed),
            }) or user
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    token = create_access_token(user)
    db.write_audit_log(user["id"], "USER_REGISTER", "users", user["id"], {"email": user["email"], "ip": ip})
    return {"success": True, "token": token, "user": user}


@api_router.post("/auth/logout-all")
def logout_all_devices(request: Request, user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    new_ver = db.increment_token_version(user["id"])
    db.write_audit_log(user["id"], "LOGOUT_ALL_DEVICES", "users", user["id"], {"tokenVersion": new_ver, "ip": _extract_client_ip(request)})
    return {"success": True, "message": "All active sessions across all devices have been revoked.", "tokenVersion": new_ver}


@api_router.post("/auth/password-reset/request")
def request_password_reset(req: PasswordResetRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"pwd-reset:{ip}", max_hits=5, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many password reset requests. Please try again later.")
    created = db.create_password_reset_token(req.email, ttl_minutes=20)
    if created:
        db.write_audit_log(created["userId"], "PWD_RESET_REQUEST", "users", created["userId"], {"ip": ip})
    # Never expose token or confirm email existence in public API responses
    return {"success": True, "message": "If an active account matches that email, a reset instruction was recorded."}


@api_router.post("/auth/password-reset/confirm")
def confirm_password_reset(req: PasswordResetConfirmRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"pwd-reset-confirm:{ip}", max_hits=8, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many reset attempts.")
    pw_error = validate_password_strength(req.newPassword)
    if pw_error:
        raise HTTPException(status_code=422, detail=pw_error)
    uid = db.consume_password_reset_token(req.token, req.newPassword)
    if not uid:
        raise HTTPException(status_code=400, detail="Reset token is invalid, expired, or already used.")
    db.write_audit_log(uid, "PWD_RESET_COMPLETE", "users", uid, {"ip": ip})
    return {"success": True, "message": "Password updated and all prior sessions revoked."}


@api_router.post("/auth/totp/setup")
def totp_setup(user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    secret = generate_totp_secret()
    db.set_totp_pending_secret(user["id"], secret)
    return {
        "success": True,
        "data": {
            "secret": secret,
            "otpauthUrl": totp_otpauth_uri(secret, user["email"]),
            "enabled": bool(user.get("totpEnabled")),
        },
    }


@api_router.post("/auth/totp/confirm")
def totp_confirm(req: TotpVerifyRequest, user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    row = db.get_user_totp_row(user["id"])
    pending = row.get("two_factor_pending_secret") if row else None
    if not pending:
        raise HTTPException(status_code=400, detail="No pending 2FA setup found. Start TOTP setup first.")
    if not verify_totp_code(pending, req.code):
        raise HTTPException(status_code=400, detail="Invalid 6-digit authenticator code.")
    db.confirm_user_totp(user["id"], pending)
    db.write_audit_log(user["id"], "TOTP_ENABLED", "users", user["id"], {})
    return {"success": True, "message": "Two-factor authentication (TOTP) enabled cleanly."}


@api_router.post("/auth/totp/verify-login")
def totp_verify_login(req: TotpVerifyRequest, request: Request):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"totp-login:{ip}", max_hits=10, window_seconds=900, block_seconds=900)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many 2FA attempts. Wait 15 minutes.")
    claims = decode_access_token(req.challengeToken or "", expected_purpose="totp_challenge")
    if not claims or not claims.get("sub"):
        raise HTTPException(status_code=401, detail="2FA challenge expired. Sign in again.")
    row = db.get_user_totp_row(claims["sub"])
    if not row or not row.get("two_factor_enabled") or not row.get("two_factor_secret"):
        raise HTTPException(status_code=400, detail="TOTP is not active for this account.")
    if not verify_totp_code(row["two_factor_secret"], req.code):
        raise HTTPException(status_code=401, detail="Invalid 6-digit authenticator code.")
    user = db.get_user_by_id(claims["sub"])
    if not user or not user.get("isActive", True):
        raise HTTPException(status_code=403, detail="Account is suspended.")
    token = create_access_token(user)
    db.write_audit_log(user["id"], "USER_LOGIN_2FA", "users", user["id"], {"ip": ip})
    return {"success": True, "token": token, "user": user}


@api_router.post("/auth/totp/disable")
def totp_disable(req: TotpVerifyRequest, user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    row = db.get_user_totp_row(user["id"])
    secret = row.get("two_factor_secret") if row else None
    if not row or not row.get("two_factor_enabled") or not secret:
        raise HTTPException(status_code=400, detail="Two-factor authentication is not enabled.")
    if not verify_totp_code(secret, req.code):
        raise HTTPException(status_code=400, detail="Current 6-digit TOTP code required to disable 2FA.")
    db.disable_user_totp(user["id"])
    db.write_audit_log(user["id"], "TOTP_DISABLED", "users", user["id"], {})
    return {"success": True, "message": "Two-factor authentication disabled."}


@api_router.get("/auth/my-data")
def dsar_export_my_data(user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    data = db.export_user_dsar_data(user["id"])
    if not data:
        raise HTTPException(status_code=404, detail="User data not found.")
    db.write_audit_log(user["id"], "DSAR_EXPORT", "users", user["id"], {})
    return {"success": True, "data": data}


@api_router.put("/auth/consents")
def update_my_consents(req: ConsentsUpdateRequest, user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    updated = db.update_user_profile(user["id"], req.model_dump(exclude_unset=True))
    db.write_audit_log(user["id"], "CONSENT_UPDATE", "users", user["id"], req.model_dump(exclude_unset=True))
    return {"success": True, "user": updated or user}


@api_router.delete("/auth/my-data")
def dsar_delete_my_account(user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    try:
        res = db.delete_or_anonymize_user_dsar(user["id"])
        return {"success": True, **res}
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@api_router.get("/auth/profile")
def get_profile(user: Dict[str, Any] = Depends(require_current_user)):
    return {"success": True, "user": user}


@api_router.put("/auth/profile")
def update_profile(req: ProfileUpdateRequest, user: Dict[str, Any] = Depends(require_current_user)):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    updated = db.update_user_profile(user["id"], req.model_dump(exclude_unset=True))
    return {"success": True, "user": updated or user}


# --- Dashboard & Sectors ---
@api_router.get("/dashboard/overview")
def get_dashboard_overview():
    pumps = _safe_get_pumps()
    sectors = db.get_sectors() if db.is_configured else []
    total = len(pumps) or 1
    crit = sum(1 for p in pumps if p["status"] == "CRITICAL")
    warn = sum(1 for p in pumps if p["status"] == "WARNING")
    healthy = sum(1 for p in pumps if p["status"] in ("HEALTHY", "STANDBY"))
    total_hectares = round(sum(float(s.get("areaHectares") or 0.0) for s in sectors), 1)
    return {
        "success": True,
        "data": {
            "fleetSummary": {
                "totalPumps": len(pumps),
                "criticalCount": crit,
                "warningCount": warn,
                "healthyCount": healthy,
                "healthyPercent": int((healthy / total) * 100) if pumps else 0,
                "warningPercent": int((warn / total) * 100) if pumps else 0,
                "criticalPercent": int((crit / total) * 100) if pumps else 0,
                "avgHealthScore": int(sum(p["healthScore"] for p in pumps) / total) if pumps else 0,
                "totalFlowRateLpm": round(sum(p["metrics"]["flowRate"] for p in pumps), 1),
                "totalPowerKw": round(sum(p["metrics"]["powerKw"] for p in pumps), 1),
                "onlinePumpsCount": len(pumps),
                "activeSectorsCount": len(sectors),
                "totalHectaresCovered": total_hectares,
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
def get_pump_rul(
    pump_id: str,
    daily_hours: float = Query(default=8.0, ge=0.5, le=24.0),
):
    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), None)
    if not pump:
        raise HTTPException(status_code=404, detail="Pump not found")

    engine = engine_registry.get_or_create(pump_id)
    if not engine.buffer:
        real_hist = db.get_recent_sensor_buffer_rows(pump_id, limit=65) if db.is_configured else []
        if real_hist:
            engine.hydrate_buffer(real_hist)
            rul_model = rul_registry.get_or_create(pump_id, mode=str(real_hist[-1].get("mode", "prototype")))
            rul_model.hydrate_from_buffer(real_hist, mode=str(real_hist[-1].get("mode", "prototype")))
            engine.process_reading(real_hist[-1])
        else:
            metrics = pump.get("metrics") or {}
            inferred_mode = "prototype" if ("ESP32" in str(pump.get("model", "")) or "AD20P" in str(pump.get("model", ""))) else "industrial"
            seed_reading = {
                "pump_id": pump_id,
                "timestamp": datetime.now(timezone.utc),
                "mode": inferred_mode,
                "sensor_00": float(metrics.get("vibrationRms", 0.0)),
                "sensor_04": 2500.0 if inferred_mode == "prototype" else 634.0,
                "sensor_05": float(metrics.get("motorCurrent", 0.0)),
                "sensor_11": float(metrics.get("motorCurrent", 0.0)),
                "sensor_13": float(metrics.get("couplingVibrationRms", 0.0)),
                "sensor_28": float(metrics.get("flowRate", 0.0)),
                "sensor_40": float(metrics.get("casingTemp", 0.0)),
                "sensor_48": metrics.get("dischargePressure"),
            }
            engine.process_reading(seed_reading)

    hybrid = engine.compute_hybrid_rul(reading=None, daily_hours=daily_hours)
    rul_h = hybrid["rul_hours"]
    health = float(pump.get("healthScore", hybrid["health_index_pct"]))
    p10 = hybrid["rul_p10_conservative_hours"]
    p90 = hybrid["rul_p90_optimistic_hours"]

    return {
        "success": True,
        "data": {
            "pumpId": pump_id,
            "rulHours": int(round(rul_h)),
            "rulWindow": f"{int(round(p10))}h – {int(round(p90))}h (P10–P90)",
            "failureMode": hybrid["active_fault_hypothesis"],
            "urgency": (
                "Immediate (0h – 12h)"
                if rul_h < 50
                else ("Priority (12h – 168h)" if rul_h < 200 else "Planned (> 168h)")
            ),
            "rulDays": hybrid["rul_days"],
            "rulCalendarYears": hybrid["rul_calendar_years"],
            "dailyDutyHours": hybrid["daily_duty_hours"],
            "rulP10ConservativeHours": p10,
            "rulP50MedianHours": hybrid["rul_p50_median_hours"],
            "rulP90OptimisticHours": p90,
            "remainingLifePct": hybrid["remaining_life_pct"],
            "overallWearAccelerationFactor": hybrid["overall_wear_acceleration_factor"],
            "confidenceScore": hybrid["confidence_score"],
            "bottleneckSubsystem": hybrid["bottleneck_subsystem"],
            "bottleneckSubsystemName": hybrid["bottleneck_subsystem_name"],
            "maintenanceUrgency": hybrid["maintenance_urgency"],
            "recommendedAction": hybrid["recommended_action"],
            "fmeaReference": hybrid["fmea_reference"],
            "subsystemBreakdown": hybrid["subsystem_breakdown"],
            "decayCurve": [
                {"hoursOperating": 0, "health": 100, "projectedDecay": 100, "thresholdWarning": 70, "thresholdTrip": 40},
                {"hoursOperating": int(round(p10)), "health": round(health, 1), "projectedDecay": round(health, 1), "thresholdWarning": 70, "thresholdTrip": 40},
                {"hoursOperating": int(round(rul_h)), "health": None, "projectedDecay": round(max(health - 15, 25), 1), "thresholdWarning": 70, "thresholdTrip": 40},
                {"hoursOperating": int(round(p90)), "health": None, "projectedDecay": round(max(health - 30, 15), 1), "thresholdWarning": 70, "thresholdTrip": 40},
            ],
        },
    }


@api_router.post("/pumps/{pump_id}/control")
def pump_control(pump_id: str, req: ControlRequest, request: Request, user: Dict[str, Any] = Depends(require_operator)):
    db.write_audit_log(user["id"], "PUMP_CONTROL", "pumps", pump_id, {"action": req.action, "ip": _extract_client_ip(request)})
    return {
        "success": True,
        "message": f"Control command '{req.action}' dispatched to pump {pump_id} controller.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# --- Alerts ---
@api_router.get("/alerts")
def get_alerts(status: Optional[str] = Query("ALL"), limit: int = Query(20, ge=1, le=200)):
    res = db.get_alerts(status_filter=status or "ALL", limit=limit)
    return {"success": True, **res}


@api_router.patch("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: str, user: Dict[str, Any] = Depends(require_operator)):
    db.mark_alert_read(alert_id)
    db.write_audit_log(user["id"], "ALERT_READ", "telemetry_alerts", alert_id, {})
    return {"success": True, "message": "Alert marked as read"}


@api_router.patch("/alerts/read-all")
def mark_all_alerts_read(user: Dict[str, Any] = Depends(require_operator)):
    db.mark_all_alerts_read()
    db.write_audit_log(user["id"], "ALERTS_READ_ALL", "telemetry_alerts", "all", {})
    return {"success": True, "message": "All alerts marked as read"}


@api_router.delete("/alerts/{alert_id}")
def dismiss_alert(alert_id: str, user: Dict[str, Any] = Depends(require_operator)):
    db.dismiss_alert(alert_id)
    db.write_audit_log(user["id"], "ALERT_DISMISS", "telemetry_alerts", alert_id, {})
    return {"success": True, "message": "Alert dismissed"}


@api_router.post("/alerts/check")
def trigger_alert_check(user: Dict[str, Any] = Depends(require_operator)):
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
def create_work_order(req: WorkOrderCreateRequest, user: Dict[str, Any] = Depends(require_operator)):
    created = db.create_work_order(req.model_dump())
    db.write_audit_log(user["id"], "CREATE_WORK_ORDER", "work_orders", created.get("id", req.pumpId), {"pumpId": req.pumpId})
    return {"success": True, "message": "Work order created in Neon DB", "data": created}


@api_router.put("/work-orders/{wo_id}")
def update_work_order(wo_id: str, payload: Dict[str, Any], user: Dict[str, Any] = Depends(require_operator)):
    updated = db.update_work_order(wo_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Work order not found")
    db.write_audit_log(user["id"], "UPDATE_WORK_ORDER", "work_orders", wo_id, {"status": payload.get("status")})
    if str(payload.get("status", "")).upper() in ("COMPLETED", "VERIFIED", "CLOSED"):
        pid = updated.get("pumpId")
        if pid and pid in rul_registry.models:
            bottleneck = (engine_registry.engines.get(pid) and (engine_registry.engines[pid].last_hybrid_rul or {}).get("bottleneck_subsystem"))
            if bottleneck:
                rul_registry.models[pid].reset_subsystem_after_maintenance(bottleneck)
    return {"success": True, "message": "Work order updated", "data": updated}


@api_router.delete("/work-orders/{wo_id}")
def delete_work_order(wo_id: str, user: Dict[str, Any] = Depends(require_operator)):
    if not db.delete_work_order(wo_id):
        raise HTTPException(status_code=404, detail="Work order not found")
    db.write_audit_log(user["id"], "DELETE_WORK_ORDER", "work_orders", wo_id, {})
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
    diag = _enrich_diagnostics_cross_domain(pump_id, diag)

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
    raw_diag = dict(payload.sensor_diagnostics or {})
    pump_id = payload.pump_id or raw_diag.get("pump_id") or "P-04"
    diag = _enrich_diagnostics_cross_domain(pump_id, raw_diag)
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
    request: Request,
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
    Accepts either `file` or `image` multipart field (JPEG/PNG/WEBP up to 10MB).
    """
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"crop-scan:{ip}", max_hits=40, window_seconds=300, block_seconds=300)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Upload rate limit exceeded. Please wait before uploading more scans.")

    upload = file or image
    if upload is None:
        raise HTTPException(status_code=422, detail="No image uploaded (expected 'file' or 'image' field)")

    img_bytes = await upload.read()
    try:
        validate_uploaded_image(img_bytes, upload.content_type, upload.filename)
    except ValueError as e:
        record_operational_alert(
            db,
            source="security.uploadBlocked",
            severity="warn",
            title="Blocked Invalid Image Upload",
            summary_ar=f"تم رفض رفع ملف غير مطابق للمواصفات في فحص المحاصيل: {e}",
            dedupe_key=f"upload:{ip}",
            dedupe_window_seconds=1800,
        )
        raise HTTPException(status_code=422, detail=str(e))
    vision_out = vision_engine.predict(img_bytes, task=task)

    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), pumps[0] if pumps else None)

    # Pull latest live hardware Track B readings when multipart form omits them
    cached_env = _get_latest_field_env(pump_id)
    merged_env = {
        "soil_moisture_pct": soil_moisture_pct if soil_moisture_pct is not None else cached_env.get("soil_moisture_pct"),
        "air_temp_c": air_temp_c if air_temp_c is not None else cached_env.get("air_temp_c"),
        "air_humidity_pct": air_humidity_pct if air_humidity_pct is not None else cached_env.get("air_humidity_pct"),
        "is_raining": is_raining if is_raining is not None else cached_env.get("is_raining"),
    }
    _record_field_env_if_present(pump_id, merged_env)

    corr = correlate_vision_with_hydraulics(
        vision_result=vision_out,
        pump_snapshot=pump,
        field_sensors=merged_env,
    )

    # Attach live Model 3 RUL for the linked pump
    linked_rul = None
    eng = engine_registry.engines.get(pump_id)
    if eng and eng.buffer:
        linked_rul = eng.compute_hybrid_rul(daily_hours=8.0)["rul_hours"]
    elif pump:
        linked_rul = pump.get("rulHours")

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
        "linkedPumpRulHours": linked_rul,
        "usedHardwareSensors": {k: v for k, v in merged_env.items() if v is not None},
        "waterStressScore": corr["water_stress_score"],
        "isLiveModel": vision_out["model_loaded"],
    }

    cross_actions = {"alertCreated": False, "workOrderCreated": False, "websocketNotified": False}
    if db.is_configured:
        try:
            db.save_crop_scan(sample)
        except Exception as e:
            logger.warning(f"Failed saving crop scan to Neon: {e}")

        try:
            cat = corr["correlation_category"]
            if cat == "IRRIGATION_FAILURE_PUMP_FAULT":
                sev = "CRITICAL" if (pump and pump.get("status") == "CRITICAL") else "WARNING"
                db.create_alert(
                    pump_id=pump_id,
                    severity=sev,
                    title=f"CV + Hydraulic Correlation: Crop Water Starvation ({pump_id})",
                    description=corr["hydraulic_correlation"],
                    value=float(corr["water_stress_score"]),
                    limit=0.75,
                    unit="stress",
                )
                cross_actions["alertCreated"] = True
                if sev == "CRITICAL":
                    enriched_diag = _enrich_diagnostics_cross_domain(
                        pump_id,
                        {"pump_id": pump_id, "status": "CRITICAL", "cv_correlation": corr},
                    )
                    wo = generate_work_order(enriched_diag)
                    db.create_work_order({
                        "id": wo["work_order_id"],
                        "pumpId": pump_id,
                        "title": f"CV-Linked Pump Intervention — {wo['failure_diagnosis'][:130]}",
                        "description": f"{corr['action']} | {wo['standards_reference']}",
                        "priority": "P1_CRITICAL",
                        "status": "SCHEDULED",
                        "estimatedDowntimeHours": wo["estimated_downtime_hours"],
                        "lotoSteps": wo["loto_safety_steps"],
                        "safetyRequirements": " | ".join(wo["loto_safety_steps"][:2]),
                    })
                    cross_actions["workOrderCreated"] = True
                await manager.broadcast_alert({
                    "type": "CROSS_DOMAIN_CV_PUMP_ALERT",
                    "pumpId": pump_id,
                    "severity": sev,
                    "correlationCategory": cat,
                    "message": corr["action"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                cross_actions["websocketNotified"] = True
            elif cat in ("BIOTIC_FUNGAL_OR_PEST_INFECTION", "NATURAL_RAIN_SATURATION"):
                db.create_alert(
                    pump_id=pump_id,
                    severity="WARNING",
                    title=f"CV Field Advisory ({cat.replace('_', ' ').title()})",
                    description=corr["action"],
                    value=float(corr["water_stress_score"]),
                    limit=0.5,
                    unit="stress",
                )
                cross_actions["alertCreated"] = True
        except Exception as e:
            logger.warning(f"Cross-domain CV alert/WO linkage skipped: {e}")

    return {
        "success": True,
        "sample": sample,
        "crossDomainActions": cross_actions,
        "modelAttribution": vision_out["model_attribution"],
        "inferenceLatencyMs": vision_out["inference_latency_ms"],
        "isLiveModel": vision_out["model_loaded"],
    }


@api_router.get("/system/coupling")
def get_system_coupling(pump_id: str = Query(default="P-04")):
    """Returns live cross-subsystem coupling state linking Hardware, ML, Model 3 RUL, CV, and RAG."""
    pumps = _safe_get_pumps()
    pump = next((p for p in pumps if p["id"] == pump_id), None)
    engine = engine_registry.engines.get(pump_id)
    scans = db.get_crop_scan_history(limit=5) if db.is_configured else []
    pump_scan = next((s for s in scans if s.get("pumpId") == pump_id), scans[0] if scans else None)
    orders = db.get_work_orders(pump_id=pump_id) if db.is_configured else []
    alerts = db.get_alerts(status_filter="ACTIVE", limit=10) if db.is_configured else {"data": []}
    return {
        "success": True,
        "pump_id": pump_id,
        "coupling_graph": {
            "ml_and_rul_shared_buffer": {
                "buffer_samples": len(engine.buffer) if engine else 0,
                "buffer_ready": bool(engine and len(engine.buffer) >= 61),
                "latest_rul": engine.compute_hybrid_rul(daily_hours=8.0) if (engine and engine.buffer) else None,
            },
            "hardware_field_environment": _get_latest_field_env(pump_id),
            "pump_db_snapshot": pump,
            "latest_cv_crop_scan": pump_scan,
            "active_alerts_for_pump": [a for a in alerts.get("data", []) if a.get("pumpId") == pump_id],
            "work_orders_for_pump": orders[:3],
            "rag_ready": True,
            "llm_keys_configured": bool(get_gemini_api_key() or get_groq_api_key()),
        },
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


# --- Settings (Redacted Public Read, Strict Admin Write) ---
def _redact_settings_for_caller(data: Dict[str, Any], caller: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if is_full_admin(caller):
        return data
    redacted = dict(data)
    redacted.pop("alertEmail", None)
    redacted.pop("webhookUrl", None)
    return redacted


@api_router.get("/settings")
def get_settings(caller: Optional[Dict[str, Any]] = Depends(get_current_user_optional)):
    try:
        if db.is_configured:
            s = db.get_settings()
            if s:
                return {"success": True, "data": _redact_settings_for_caller(s, caller)}
    except Exception as e:
        logger.warning(f"DB get_settings fallback: {e}")
    return {"success": True, "data": _redact_settings_for_caller(FALLBACK_SETTINGS, caller)}


@api_router.put("/settings")
def update_settings(req: SettingsUpdateRequest, admin: Dict[str, Any] = Depends(require_admin_section("customize"))):
    updates = req.model_dump(exclude_unset=True)
    try:
        if db.is_configured:
            updated = db.update_settings(updates)
            db.write_audit_log(admin["id"], "UPDATE_THRESHOLD_SETTINGS", "system_thresholds", "1", updates)
            return {"success": True, "message": "Settings updated in Neon DB", "data": updated}
    except Exception as e:
        logger.warning(f"DB update_settings fallback: {e}")
    FALLBACK_SETTINGS.update(updates)
    return {"success": True, "message": "Settings updated", "data": FALLBACK_SETTINGS}


# --- Security Watchdog, Client Crash Monitor, 48h Breach Box & Cron Endpoints ---
@api_router.post("/security/client-error")
def report_client_watchdog_event(req: ClientErrorReportRequest, request: Request):
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"client-watchdog:{ip}", max_hits=25, window_seconds=60, block_seconds=300)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Client telemetry rate limit exceeded.")

    kind = str(req.kind or "error").strip().lower()
    if kind not in ("error", "rejection", "lcp"):
        kind = "error"
    path = (str(req.path or "/").split("?", 1)[0])[:160] or "/"

    # Suppress background-tab or phone-lock slow-page false positives
    if req.isHidden:
        return {"success": True, "ignored": "hidden_tab"}
    if kind == "lcp":
        lcp_ms = float(req.lcpMs or 0)
        if lcp_ms <= 0 or lcp_ms > 60_000:
            return {"success": True, "ignored": "unrealistic_lcp_duration"}
        if lcp_ms < 4500:
            return {"success": True, "ignored": "within_budget"}

    source = f"client.{kind}"
    msg_clean = str(req.message or kind)[:220]
    severity = "warn" if kind == "lcp" else "error"
    res = record_operational_alert(
        db,
        source=source,
        severity=severity,
        title=f"Client {kind.upper()} on {path}",
        summary_ar=f"رُصد بطء أو خطأ في صفحة ({path}): {msg_clean}",
        details={"kind": kind, "path": path, "lcpMs": req.lcpMs, "message": msg_clean},
        dedupe_key=f"client:{kind}:{path}",
        dedupe_window_seconds=3600,
        notify_admin=(kind != "lcp"),
        dispatch_workflow=False,
    )
    return {"success": True, **res}


@api_router.post("/security/breach-report", status_code=status.HTTP_201_CREATED)
def submit_breach_report(
    req: BreachReportRequest,
    request: Request,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database connection required.")
    ip = _extract_client_ip(request)
    gate = db.check_and_bump_rate_limit(f"breach-report:{ip}", max_hits=5, window_seconds=3600, block_seconds=3600)
    if not gate["allowed"]:
        raise HTTPException(status_code=429, detail="Too many breach reports submitted recently.")

    desc = (req.description or "").strip()
    if len(desc) < 10:
        raise HTTPException(status_code=422, detail="Please provide a clear description (minimum 10 characters).")

    report = db.create_breach_report(
        reporter_email=req.reporterEmail.strip().lower(),
        description=desc,
        reporter_name=(req.reporterName or "").strip(),
        category=(req.category or "suspected_leak").strip(),
        affected_scope=(req.affectedScope or "").strip(),
        reporter_user_id=current_user["id"] if current_user else None,
    )
    record_operational_alert(
        db,
        source="security.breachReport",
        severity="critical",
        title="48h Security Breach Report Received",
        summary_ar=f"وصل بلاغ اشتباه تسريب بيانات من {req.reporterEmail.strip().lower()} ويتطلب مراجعة خلال 48 ساعة.",
        details={"reportId": report["id"], "category": req.category},
        dedupe_key=f"breach:{report['id']}",
        dedupe_window_seconds=300,
        notify_admin=True,
        dispatch_workflow=True,
    )
    return {"success": True, "data": report}


@api_router.api_route("/system/watchdog-status", methods=["GET", "POST"])
def system_watchdog_status(authorization: Optional[str] = Header(default=None)):
    _verify_cron_bearer(authorization)
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database is not configured.")
    return db.get_watchdog_snapshot()


@api_router.api_route("/system/cron-jobs", methods=["GET", "POST"])
def system_run_cron_jobs(authorization: Optional[str] = Header(default=None)):
    _verify_cron_bearer(authorization)
    if not db.is_configured:
        raise HTTPException(status_code=503, detail="Database is not configured.")
    custom_cfg = (db.get_site_customizations(include_secrets=True) or {}).get("customConfig") or {}
    wa_cfg = resolve_whatsapp_config(custom_cfg)
    result = db.process_background_jobs(
        lambda to, text: send_whatsapp_via_pro(to, text, cfg=wa_cfg),
        limit=20,
    )
    return {"success": True, "summary": result}


@api_router.api_route("/store", methods=["GET", "POST"])
def system_store_cron_alias(
    cron: Optional[str] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
):
    if cron == "watchdog-status":
        return system_watchdog_status(authorization=authorization)
    if cron == "jobs":
        return system_run_cron_jobs(authorization=authorization)
    raise HTTPException(status_code=404, detail="Unknown cron action.")


# --- Public First-Party Visitor Analytics & Site Configuration ---
@api_router.post("/analytics/track")
def track_visitor(
    req: VisitorTrackRequest,
    request: Request,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    consent = str(req.cookie_consent or req.cookie_consent_status or "").strip().lower()
    if consent != "accepted":
        # Allow follow-up dwell 'leave' beacons only when attached to an already-consented session
        if consent or not req.session_id or not (db.is_configured and db.is_visitor_session_consented(req.session_id)):
            return {"success": True, "data": {"tracked": False, "reason": "consent_required"}}
        consent = "accepted"
    if not db.is_configured:
        return {"success": True, "data": {"tracked": False}}
    try:
        payload = req.model_dump()
        evt = str(payload.get("event_type") or "pageview").lower()
        if evt == "page_view":
            evt = "pageview"
        elif evt == "page_leave":
            evt = "leave"
        payload["event_type"] = evt
        payload["cookie_consent"] = consent
        if not payload.get("referrer") and payload.get("referrer_url"):
            payload["referrer"] = payload["referrer_url"]
        if not payload.get("cookie_consent") and payload.get("cookie_consent_status"):
            payload["cookie_consent"] = payload["cookie_consent_status"]
        if not payload.get("action_meta") and payload.get("action_metadata"):
            payload["action_meta"] = payload["action_metadata"]
        # Data minimization: keep only visitor cookie ID if passed, never store arbitrary browser cookies
        if isinstance(payload.get("cookies"), dict):
            vid_val = payload["cookies"].get("agripulse_vid")
            payload["cookies"] = {"agripulse_vid": vid_val} if vid_val else {}
        if current_user and not payload.get("user_id"):
            payload["user_id"] = current_user["id"]
        res = db.track_visitor_event(
            payload,
            client_ip=_extract_client_ip(request),
            user_agent=request.headers.get("user-agent", ""),
        )
        return {"success": True, "data": res}
    except Exception as e:
        logger.warning(f"Visitor track error: {e}")
        return {"success": False, "error": "Analytics event skipped."}


@api_router.get("/public/config")
def get_public_config():
    if not db.is_configured:
        return {"success": True, "data": {"customizations": sanitize_customizations_for_public({}), "navItems": []}}
    try:
        return {
            "success": True,
            "data": {
                "customizations": db.get_site_customizations(include_secrets=False),
                "navItems": db.get_ui_nav_items(),
            },
        }
    except Exception as e:
        logger.warning(f"Public config error: {e}")
        return {"success": True, "data": {"customizations": sanitize_customizations_for_public({}), "navItems": []}}


# --- Admin-Only Control Center Endpoints (RBAC Enforced per Section) ---
@api_router.get("/admin/overview")
def admin_overview(admin: Dict[str, Any] = Depends(require_admin)):
    return {
        "success": True,
        "data": {
            "analytics": db.admin_get_analytics_summary(),
            "esp32Devices": db.admin_get_esp32_devices(),
            "customizations": db.get_site_customizations(include_secrets=False),
            "navItems": db.get_ui_nav_items(),
        },
    }


@api_router.get("/admin/visitors/{session_id}")
def admin_visitor_timeline(session_id: str, admin: Dict[str, Any] = Depends(require_admin_section("visitors"))):
    return {"success": True, "data": db.admin_get_session_timeline(session_id)}


@api_router.get("/admin/visitors-paginated")
def admin_visitors_paginated(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: str = Query(""),
    source: str = Query("ALL"),
    admin: Dict[str, Any] = Depends(require_admin_section("visitors")),
):
    return {"success": True, "data": db.admin_list_visitors_paginated(page=page, limit=limit, search=search, source=source)}


@api_router.get("/admin/users")
def admin_get_users(admin: Dict[str, Any] = Depends(require_admin_section("users"))):
    return {"success": True, "data": db.admin_list_users()}


@api_router.get("/admin/users-paginated")
def admin_get_users_paginated(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: str = Query(""),
    role: str = Query("ALL"),
    admin: Dict[str, Any] = Depends(require_admin_section("users")),
):
    return {"success": True, "data": db.admin_list_users_paginated(page=page, limit=limit, search=search, role=role)}


@api_router.post("/admin/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(req: AdminCreateUserRequest, request: Request, admin: Dict[str, Any] = Depends(require_full_admin)):
    pw_error = validate_password_strength(req.password)
    if pw_error:
        raise HTTPException(status_code=422, detail=pw_error)
    try:
        user = db.register_user(
            name=req.fullName,
            email=req.email,
            password=req.password,
            role_name=req.role,
            plan_tier=req.planTier,
            billing_status=req.billingStatus,
            monthly_price_usd=req.monthlyPriceUsd,
            permissions=req.permissions,
            user_settings=req.settings,
            notes=req.notes,
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    db.write_audit_log(admin["id"], "ADMIN_CREATE_USER", "users", user["id"], {"email": user["email"], "role": req.role, "ip": _extract_client_ip(request)})
    return {"success": True, "data": user}


@api_router.put("/admin/users/{user_id}")
def admin_edit_user(user_id: str, req: AdminUpdateUserRequest, admin: Dict[str, Any] = Depends(require_full_admin)):
    payload = req.model_dump(exclude_unset=True)
    if payload.get("newPassword"):
        pw_error = validate_password_strength(str(payload["newPassword"]))
        if pw_error:
            raise HTTPException(status_code=422, detail=pw_error)
    try:
        updated = db.admin_update_user(user_id, payload, admin_id=admin["id"])
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"success": True, "data": updated}


@api_router.delete("/admin/users/{user_id}")
def admin_remove_user(user_id: str, admin: Dict[str, Any] = Depends(require_full_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own active admin account.")
    if not db.admin_delete_user(user_id, admin_id=admin["id"]):
        raise HTTPException(status_code=403, detail="User not found or protected primary owner.")
    return {"success": True, "message": "User deleted."}


@api_router.get("/admin/billing")
def admin_get_billing(admin: Dict[str, Any] = Depends(require_admin_section("billing"))):
    return {
        "success": True,
        "data": {
            "transactions": db.admin_list_billing_transactions(limit=150),
            "users": db.admin_list_users(),
        },
    }


@api_router.post("/admin/billing", status_code=status.HTTP_201_CREATED)
def admin_add_payment(req: AdminBillingRequest, admin: Dict[str, Any] = Depends(require_admin_section("billing"))):
    tx = db.admin_record_payment(req.model_dump(), admin_id=admin["id"])
    return {"success": True, "data": tx}


@api_router.get("/admin/customizations")
def admin_get_customizations(admin: Dict[str, Any] = Depends(require_admin_section("customize"))):
    return {
        "success": True,
        "data": {
            "customizations": db.get_site_customizations(include_secrets=False),
            "navItems": db.get_ui_nav_items(),
        },
    }


@api_router.put("/admin/customizations")
def admin_put_customizations(req: AdminCustomizationsRequest, admin: Dict[str, Any] = Depends(require_admin_section("customize"))):
    payload = req.model_dump(exclude_unset=True)
    # Preserve existing stored WhatsApp credentials inside customConfig if redacted/omitted
    if isinstance(payload.get("customConfig"), dict):
        cur_full = db.get_site_customizations(include_secrets=True).get("customConfig") or {}
        if isinstance(cur_full.get("whatsappConfig"), dict) and "whatsappConfig" not in payload["customConfig"]:
            payload["customConfig"]["whatsappConfig"] = cur_full["whatsappConfig"]
    updated = db.update_site_customizations(payload, admin_id=admin["id"])
    return {"success": True, "data": sanitize_customizations_for_public(updated)}


@api_router.put("/admin/nav-items/{item_id}")
def admin_put_nav_item(item_id: str, req: AdminNavItemRequest, admin: Dict[str, Any] = Depends(require_admin_section("customize"))):
    updated = db.update_ui_nav_item(item_id, req.model_dump(exclude_unset=True), admin_id=admin["id"])
    return {"success": True, "data": updated}


@api_router.get("/admin/security/overview")
def admin_security_overview(admin: Dict[str, Any] = Depends(require_admin_section("security"))):
    return {
        "success": True,
        "data": {
            "alerts": db.list_system_alerts(limit=50),
            "breachReports": db.list_breach_reports(limit=50),
            "auditLogs": db.admin_get_audit_logs(limit=100),
            "totpEnabled": bool(admin.get("totpEnabled")),
        },
    }


@api_router.patch("/admin/security/alerts/{alert_id}/resolve")
def admin_resolve_security_alert(alert_id: str, admin: Dict[str, Any] = Depends(require_admin_section("security"))):
    if not db.resolve_system_alert(alert_id, admin_id=admin["id"]):
        raise HTTPException(status_code=404, detail="System alert not found.")
    return {"success": True, "message": "System alert resolved."}


@api_router.patch("/admin/security/breaches/{report_id}")
def admin_update_breach_status(
    report_id: str,
    req: BreachReportUpdateRequest,
    admin: Dict[str, Any] = Depends(require_admin_section("security")),
):
    try:
        ok = db.update_breach_report_status(report_id, req.status, admin_notes=req.adminNotes or "", admin_id=admin["id"])
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if not ok:
        raise HTTPException(status_code=404, detail="Breach report not found.")
    return {"success": True, "message": "Breach report updated."}


@api_router.get("/admin/whatsapp/overview")
def admin_whatsapp_overview(admin: Dict[str, Any] = Depends(require_admin_section("whatsapp"))):
    custom_cfg = (db.get_site_customizations(include_secrets=True) or {}).get("customConfig") or {}
    wa_cfg = resolve_whatsapp_config(custom_cfg)
    return {
        "success": True,
        "data": {
            "config": {
                "enabled": wa_cfg["enabled"],
                "configured": wa_cfg["configured"],
                "url": wa_cfg["baseUrl"],
                "email": wa_cfg["email"],
                "hasPassword": bool(wa_cfg["password"]),
                "adminPhone": wa_cfg["recipient"],
                "autoAlertCritical": wa_cfg["autoAlertCritical"],
                "autoAlertSecurity": wa_cfg["autoAlertSecurity"],
            },
            "logs": db.list_whatsapp_notifications(limit=50),
        },
    }


@api_router.put("/admin/whatsapp/config")
def admin_save_whatsapp_config(req: WhatsAppConfigUpdateRequest, admin: Dict[str, Any] = Depends(require_admin_section("whatsapp"))):
    cur_full = db.get_site_customizations(include_secrets=True) or {}
    custom_cfg = dict(cur_full.get("customConfig") or {})
    wa = dict(custom_cfg.get("whatsappConfig") or {})
    patch = req.model_dump(exclude_unset=True)
    for k, v in patch.items():
        if k == "password" and (v is None or str(v).strip() == ""):
            continue
        wa[k] = v
    custom_cfg["whatsappConfig"] = wa
    db.update_site_customizations({"customConfig": custom_cfg}, admin_id=admin["id"])
    return {"success": True, "message": "WhatsApp Pro alert configuration saved."}


@api_router.post("/admin/whatsapp/test")
def admin_test_whatsapp_alert(req: WhatsAppTestRequest, admin: Dict[str, Any] = Depends(require_admin_section("whatsapp"))):
    custom_cfg = (db.get_site_customizations(include_secrets=True) or {}).get("customConfig") or {}
    wa_cfg = resolve_whatsapp_config(custom_cfg)
    to_num = req.to or wa_cfg["recipient"]
    msg = req.message or format_plain_arabic_alert(
        "watchdog.test",
        "info",
        title="رسالة تجربة من لوحة إدارة AgriPulse",
        summary_ar="تم ربط نظام المراقبة والأمان بنجاح وإرسال رسالة الاختبار هذه.",
    )
    res = send_whatsapp_via_pro(to_num, msg, cfg=wa_cfg)
    db.log_whatsapp_notification(
        recipient=to_num or "",
        category="watchdog.test",
        message_preview=msg[:300],
        dedupe_key=f"test:{int(time.time())}",
        status="sent" if res.get("sent") else "failed",
        error_message=res.get("reason", ""),
    )
    return {"success": bool(res.get("sent")), "result": res}


@api_router.get("/admin/hardware")
def admin_get_hardware(admin: Dict[str, Any] = Depends(require_admin_section("hardware"))):
    return {
        "success": True,
        "data": {
            "devices": db.admin_get_esp32_devices(),
            "pumps": _safe_get_pumps(),
        },
    }


@api_router.get("/admin/audit-logs")
def admin_get_logs(admin: Dict[str, Any] = Depends(require_admin_section("security"))):
    return {"success": True, "data": db.admin_get_audit_logs(limit=150)}


@api_router.post("/admin/purge")
def admin_purge(req: AdminPurgeRequest, admin: Dict[str, Any] = Depends(require_full_admin)):
    if req.scope in ("telemetry", "all_operational"):
        engine_registry.engines.clear()
        rul_registry.models.clear()
        _latest_field_env.clear()
    deleted = db.admin_purge_data(req.scope, admin_id=admin["id"])
    return {"success": True, "deleted": deleted}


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


FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"
SERVE_FRONTEND = os.getenv("SERVE_FRONTEND_DIST", "").strip().lower() in ("1", "true", "yes")

if SERVE_FRONTEND and (FRONTEND_DIST_DIR / "index.html").is_file():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    _API_PREFIXES = ("api", "ws", "docs", "redoc", "openapi.json", "predict", "rul", "ai", "health", "config")

    @app.get("/")
    def serve_spa_root():
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))

    @app.get("/{full_path:path}")
    def serve_spa_fallback(full_path: str):
        first_seg = full_path.strip("/").split("/", 1)[0]
        if first_seg in _API_PREFIXES:
            raise HTTPException(status_code=404, detail="Endpoint not found")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
else:
    @app.get("/")
    def root_health_alias():
        return health_check()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
