# AgriPulse — Autonomous Irrigation Pump Predictive Maintenance, RAG Engineering Assistant & Crop Vision Platform

**AgriPulse** is an end-to-end Industrial IoT, Predictive Maintenance, Engineering RAG, and Precision Agriculture Computer Vision platform built as a Mansoura University Artificial Intelligence Graduation Project.

It unifies two tightly coupled tracks through a single **FastAPI Unified Gateway**, persisted in **Neon Serverless PostgreSQL**, and visualized in a localized **React + Vite Dashboard**:

1. **Track A — Pump Predictive Maintenance (ML + Engineering RAG):** Real-time multi-sensor fault risk scoring (`ExtraTreesClassifier`), stagnation/decoupling protection, Weibull Remaining Useful Life (RUL) estimation, ChromaDB semantic retrieval over ISO/ANSI/FMEA standards, and automated Lockout/Tagout (LOTO) maintenance work orders.
2. **Track B — Crop Vision & Agro-Hydraulic Correlator (CV ONNX):** Real-time ONNX Runtime vision models for **38-class Crop Leaf Pathology** (`LeafVision` on PlantVillage) and **Multi-Source Fruit Ripeness** (`FruitRipeness`), fused with pump flow rates and ESP32 micro-climate sensors (`Capacitive Soil Moisture v1.2`, `DHT22`, `Raindrop`) to separate irrigation pump starvation from biotic fungal/pest outbreaks.

---

## 1. System Architecture

```text
+-----------------------------------------------------------------------------------+
|                      FRONTEND DASHBOARD (React 18 + Vite + Tailwind)              |
|  Home · Live Ops · Predictive Intel · AI RAG Chat · Field Vision · Maintenance    |
+-----------------------------------------+-----------------------------------------+
                                          | REST (/api/v1/*) + WebSockets (/ws/*)
+-----------------------------------------v-----------------------------------------+
|                    UNIFIED GATEWAY (FastAPI — backend/main.py, Port 8000)         |
|  - Railway-Compatible Routes: /health, /config, /predict, /ai/chat, /ai/work-order|
|  - Dashboard Routes: /api/v1/pumps, /alerts, /work-orders, /crop-scan, /settings  |
+----+-------------------------------+------------------------------+---------------+
     |                               |                              |
     v                               v                              v
+----+--------------------+  +-------+--------------------+  +------+---------------+
| Track A: ML Engine      |  | RAG Engineering Assistant  |  | Track B: CV Engine   |
| ml/src/realtime_engine  |  | rag/rag_engine.py          |  | cv/inference.py      |
| - ExtraTreesClassifier  |  | - ChromaDB (318 chunks)    |  | - LeafVision ONNX    |
| - 61-min Rolling Buffer |  | - 5 PDFs + 8 FMEA specs    |  | - FruitRipeness ONNX |
| - Stagnation Guard      |  | - Gemini -> Groq -> Local  |  | - Agro-Hydraulic     |
| - Weibull RUL Estimator |  |   Grounded Synthesis       |  |   Correlator (4-case)|
+----+--------------------+  +-------+--------------------+  +------+---------------+
     |                               |                              |
     +-------------------------------+------------------------------+
                                     |
                                     v
+-----------------------------------------------------------------------------------+
|                   NEON SERVERLESS POSTGRESQL (backend/database/db.py)             |
|  pumps · sensor_telemetry · weibull_predictions · telemetry_alerts · work_orders  |
|  loto_checklists · rag_documents · field_crop_scans · spare_parts · users · roles |
+-----------------------------------------------------------------------------------+
                                     ^
                                     | Wi-Fi Telemetry & Browser Camera Capture
+------------------------------------+----------------------------------------------+
|                   PHYSICAL HARDWARE RIG (ESP32 + ADS1115 + 12V Pump)              |
|  Track A Sensors: 2x ADXL345, ACS712 20A, DS18B20, YF-S201B Flow Meter            |
|  Track B Sensors: Browser WebRTC / Mobile Camera, Soil v1.2, DHT22, Raindrop      |
+-----------------------------------------------------------------------------------+
```

---

## 2. Hardware Allocation: Predictive Maintenance (ML) vs. Computer Vision (CV)

Refer to [AgriPulse_Hardware_Wiring_and_Flow_Report.pdf](reports/AgriPulse_Hardware_Wiring_and_Flow_Report.pdf), [docs/SYSTEM_AUDIT_AND_RECONCILIATION.md](docs/SYSTEM_AUDIT_AND_RECONCILIATION.md), and the interactive wiring simulator [AgriPulse — محاكاة التوصيلات.html](AgriPulse%20—%20محاكاة%20التوصيلات.html).

| Subsystem | Physical Component | ESP32 Interface / Bus | Mapped Feature / System Role |
| :--- | :--- | :--- | :--- |
| **Shared Edge Controller & Power** | **ESP32 DevKit V1 (30-Pin)**, S-60-12 (12V 5A PSU), LM2596 (5V Buck), **ADS1115** (16-bit I2C ADC `0x48`) | `GPIO 21` (SDA), `GPIO 22` (SCL), Wi-Fi HTTPS | Clean 16-bit ADC sampling + JSON telemetry streaming (`iot/pcb/` KiCad/Eagle files included) |
| **Track A: ML (Pump Diagnostics)** | **ADXL345 #1** (Motor Bearing Vib) | I2C `0x53` | `sensor_00` — Motor radial/bearing RMS vibration |
| **Track A: ML (Pump Diagnostics)** | **ADXL345 #2** (Coupling Guard Vib) | I2C `0x1D` (`SDO`->`3.3V`) | `sensor_13` — Pump coupling misalignment RMS vibration |
| **Track A: ML (Pump Diagnostics)** | **ACS712 20A** Current Sensor | `ADS1115 A0` | `sensor_05` — Motor supply electrical draw / overload / dry-run drop |
| **Track A: ML (Pump Diagnostics)** | **DS18B20** Waterproof Temp Probe | `GPIO 4` (1-Wire + 4.7k pull-up) | `sensor_40` — Motor bearing housing thermal rise |
| **Track A + Track B Bridge** | **YF-S201B** Hall Flow Meter + **AD20P** 12V Pump | `GPIO 34` (10k:10k voltage divider) | `sensor_28` — Delivery flow rate (L/min); shared between ML cavitation detection & CV water-stress correlation |
| **Track A: Optional Industrial Channels** | Optical Tachometer (`sensor_04`), Phase B Current (`sensor_11`), G1/4 Pressure (`sensor_48`) | Optional industrial expansion | On the 12V benchtop rig (`mode="prototype"`), `sensor_04` and `sensor_11` are safely auto-proxied in `ml/src/ml_schemas.py` |
| **Track B: CV + Field Correlator** | **Mobile / Laptop Camera** | Browser WebRTC (`FieldVisionPage`) | Captures crop leaves or orchard fruit -> `POST /api/v1/crop-scan` (`LeafVision` / `FruitRipeness` ONNX) |
| **Track B: CV + Field Correlator** | **Capacitive Soil Moisture v1.2** | `ADS1115 A1` | Soil dryness confirmation (`< 30%` distinguishes water starvation from fungal blotch) |
| **Track B: CV + Field Correlator** | **DHT22** Air Temp & Humidity | `GPIO 32` | Ambient humidity (`> 78%` flags fungal spore risk e.g. Late Blight vs. drought stress) |
| **Track B: CV + Field Correlator** | **Raindrop Sensor Module** | `ADS1115 A2` | Wet foliage / rainwater disambiguation to suppress false irrigation alarms |

---

## 3. Repository Directory Structure

```text
AgriPulse/
├── backend/
│   ├── main.py                      # Unified FastAPI Gateway (v3.0, port 8000)
│   ├── database/
│   │   ├── schema.sql               # 13-section PostgreSQL schema (RBAC, Pumps, Telemetry, RUL, FMEA, CV)
│   │   ├── seed_data.sql            # Operational seed data (pumps, sectors, alerts, LOTO, FMEA)
│   │   ├── models.py                # SQLAlchemy 2.0 ORM definitions
│   │   └── db.py                    # psycopg3 Neon persistence helper (auto-loads .env)
│   └── tests/
│       └── test_unified_system.py   # End-to-end integration tests (ML, RAG, CV ONNX, Correlator, Neon)
├── cv/
│   ├── inference.py                 # ONNX Runtime VisionEngine (LeafVision + FruitRipeness + 5-crop localization)
│   ├── correlator.py                # 4-Case Agro-Hydraulic Correlator (Pump vs Pest vs Healthy)
│   ├── models/
│   │   ├── leaf_vision/             # PlantVillage 38-class ONNX (17.29 MB) + model.json + evaluation.json
│   │   └── ripeness/                # Multi-source Fruit Ripeness ONNX (6.34 MB) + benchmark.json
│   ├── scripts/
│   │   ├── prepare_datasets.py      # Multi-source leak-free HF/Kaggle dataset acquisition & formatting
│   │   └── train_leaf_vision.py     # GPU training & ONNX export for 38-class PlantVillage LeafVision
│   └── fruit-vision/                # Modular binary CV training, evaluation, ONNX export & benchmark package
├── docs/
│   ├── SYSTEM_AUDIT_AND_RECONCILIATION.md
│   ├── AgriPulse_Graduation_Project_Comprehensive_System.md
│   └── tsnem/                       # v3.0 AI architecture, Hardware Procurement & Instrumentation PDFs/MDs
├── frontend/
│   ├── src/pages/                   # Home, LiveOps, PredictiveIntelligence, AIDiagnostics, FieldVision, Maintenance, etc.
│   └── src/services/api/            # FastAPI local + Railway fallback service clients
├── iot/
│   └── pcb/                         # AgriPulse_Edge_Controller Eagle/CAD schematic & board files
├── ml/
│   ├── models/strict/               # pump_engine_strict.pkl (ExtraTreesClassifier) & model_config.json
│   ├── models/v1/                   # Offline LOFO benchmark cards (XGBoost/LightGBM risk & RUL reports)
│   ├── src/
│   │   ├── ml_config.py             # Calibrated thresholds & physical mappings
│   │   ├── ml_schemas.py            # Industrial + Prototype telemetry Pydantic schemas
│   │   ├── diagnostics_engine.py    # Root-cause attribution & upgraded stagnation guard
│   │   └── realtime_engine.py       # 61-min rolling buffer + buffer hydration + Weibull RUL estimation
│   └── scripts/
│       ├── stress_test_suite.py     # Adversarial debouncing, decoupling & throughput tests
│       └── replay_event6.py         # Historical pump Event 6 lead-time verification
├── rag/
│   ├── ingestion.py                 # Chunks & embeds PDFs + FMEA + Architecture + Code into ChromaDB
│   ├── rag_engine.py                # Hybrid FMEA + Native ChromaDB + LangChain + Gemini/Groq/Local RAG
│   ├── chroma_db/                   # Persisted 318-chunk ChromaDB vector database
│   └── kb/
│       ├── fmea/                    # 8 specialized FMEA engineering markdown specs
│       └── manuals/                 # 5 industrial reference PDFs (ISO 10816-3, Centrifugal Pumps, etc.)
├── reports/                         # Hardware wiring/flow PDF & system integration architecture reports
├── scripts/                         # Hardware PDF generator & GitHub sync utilities
├── .env.example                     # Safe environment template (no secrets)
├── requirements.txt                 # Unified Python dependencies
├── run_backend.bat                  # Local FastAPI launcher (uvicorn backend.main:app --port 8000)
└── run_frontend.bat                 # Local Vite dev server launcher
```

---

## 4. AI Subsystems & Verified Benchmarks

### A. Predictive Maintenance ML Engine (`ml/`)
- **Strict Real-Time Risk Classifier (`ml/models/strict/pump_engine_strict.pkl`):**
  - Architecture: `ExtraTreesClassifier` (`n_estimators=150`, `max_depth=12`, `random_state=42`) trained on 220,320 rows of two-stage centrifugal pump telemetry (April–May train, June normal calibration, July–August blind test).
  - Features: `28` rolling statistical/delta features over a `61`-minute warmup buffer (`15`-minute smoothing window) across 7 core sensors (`sensor_00, sensor_04, sensor_05, sensor_11, sensor_13, sensor_28, sensor_40`).
  - Calibrated Thresholds: `WARNING >= 0.3017`, `CRITICAL >= 0.3691`.
  - Blind Test Metrics (`model_config.json`): `ROC-AUC = 0.8878`, `PR-AUC = 0.0192`, Event 6 lead time = `46.0 min`, Event 7 lead time = `70.0 min`.
- **Upgrades Integrated in This Repo:**
  - Fixed `check_sensor_stagnation()` in [ml/src/diagnostics_engine.py](ml/src/diagnostics_engine.py) so hard-zero decoupling on **`sensor_13`** and **`sensor_05`** is caught accurately without false positives on steady `sensor_04`, `sensor_11`, `sensor_28`, `sensor_40`, or auto-proxied `prototype` channels.
  - Added Neon historical buffer hydration (`/api/v1/predict?hydrate_if_cold=true`) and Weibull Remaining Useful Life (`rul_hours`, `rul_window`) output in [ml/src/realtime_engine.py](ml/src/realtime_engine.py).
  - Observed Local Simulation & Stress Tests:
    - `stress_test_suite.py`: Spike Debouncing `3/3 suppressed`; Sensor Decoupling flagged `['sensor_05', 'sensor_13']`; Prototype Mode escalated to `CRITICAL`; **650 inferences in `2.14s` (`3.28 ms/req`)**.
    - `replay_event6.py`: `[WARNING] Min 114 | Risk=0.3428 | RUL=169h | Sensor=sensor_13` -> `[CRITICAL] Min 125 | Risk=0.4040 | RUL=14h | Sensor=sensor_13`.

### B. Engineering RAG & Maintenance Assistant (`rag/`)
- **Knowledge Base Index (`rag/chroma_db/`):** Rebuilt via `rag/ingestion.py` -> **`318` embedded text chunks from `76` source documents/pages** covering all `5` engineering PDF manuals (`ISO-10816-3-2009.pdf`, `centrifugalpumps.pdf`, `FMEA.pdf`, `Handbook_of_Reliability_Prediction_Procedures_for_Mechanical_Equipment_15_May_2011_pp_235.pdf`, `AMME-Volume 15...pdf`), all `8` FMEA specs (`rag/kb/fmea/*.md`), `AI_Technical_Architecture.md`, `Hardware_Team_Reference.md`, `Hardware_Procurement_Report.md`, `SYSTEM_AUDIT_AND_RECONCILIATION.md`, `ml_schemas.py`, and `diagnostics_engine.py`.
- **Retrieval & Resilience Chain ([rag/rag_engine.py](rag/rag_engine.py)):** Direct deterministic FMEA spec routing + fast native `chromadb` ONNX vector search + LangChain `HuggingFaceEmbeddings` fallback, routed through **`Gemini API -> Groq API -> Deterministic Grounded Local RAG Synthesis`** (with LOTO safety checklists and inspection steps).

### C. Computer Vision ONNX Models & Agro-Hydraulic Correlator (`cv/`)
- **Why We Upgraded the CV Datasets & Calibration:**
  - The Kaggle `leftin/fruit-ripeness-unripe-ripe-and-rotten` dataset flagged in `cv/fruit-vision/HANDOVER.md` suffered from filename/background leakage (`ripe` images saved as `Screen Shot ...` vs. numbered `.jpg` `unripe` images) and lacked crop-leaf pathology.
  - Meanwhile, the CV team's Colab notebooks trained strong offline ResNet50 models (`imsparsh/deepweeds`: `93.81%` test acc across 9 weed species; `abdallahalidev/plantvillage-dataset`: `99.41%` test acc across 38 classes) but did not export weights to the backend.
  - Furthermore, we fixed a threshold-selection bug in `cv/fruit-vision/src/fruitvision/evaluation/metrics.py` (`select_threshold` previously chose `min(t)` hitting `target_precision=0.90`, collapsing the threshold to `4.94e-5` and dropping test accuracy to `89.86%`). Selecting the best-F1 threshold at `target_precision: 0.98` raised held-out test accuracy to **`98.01%`**.
- **Trained & Exported Production ONNX Models (`cv/models/`):**

| Model Artifact | Task & Dataset | Architecture | Split Sizes | Held-Out Test Performance | Artifact Size & Speed |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`cv/models/leaf_vision/model.onnx`** | **38-Class Crop Leaf Pathology** (`BrandonFors/Plant-Diseases-PlantVillage-Dataset`, 54,305 images across Apple, Corn, Grape, Tomato, Potato, Peach, Citrus, etc.) | `MobileNetV3-Large` (GPU AMP + ONNX opset 18) | Train: `39,111` / Val: `4,345` / Test: `10,849` | **Val Acc:** `99.15%`<br>**Test Acc:** `98.63%`<br>**Macro F1:** `0.9828`<br>ONNX diff: `7e-06` | `17.29 MB` |
| **`cv/models/ripeness/model.onnx`** | **Multi-Source Fruit Ripeness** (`unripe` vs `ripe` across Apple, Banana, Mango from `Carlosmg23/fruit-ripeness-12clases` + `darthraider/fruit-ripeness-detection-dataset`) | `MobileNetV3-Small` (Group-leakage dedup + calibrated threshold `0.2567`) | Train: `7,959` / Val: `1,706` / Test: `1,706` (`11,371` total clean) | **Test Acc:** `98.01%`<br>**Precision:** `97.68%`<br>**Recall:** `99.02%`<br>**F1:** `0.9835`<br>**ROC-AUC:** `0.9956` | `6.34 MB`<br>**`11.65 ms` mean (`85.8 FPS`)** on CPU ONNX Runtime |

- **Agro-Hydraulic Correlator ([cv/correlator.py](cv/correlator.py)):** Combines Vision output with live Pump status (`sensor_28` delivery flow, discharge pressure) and ESP32 field sensors (`soil_moisture_pct`, `air_humidity_pct`, `is_raining`) into 4 engineering triage categories:
  1. `RAIN_INDUCED_WETNESS`
  2. `IRRIGATION_FAILURE_PUMP_FAULT`
  3. `BIOTIC_FUNGAL_OR_PEST_INFECTION`
  4. `HEALTHY_IRRIGATION_NOMINAL`

---

## 5. Setup & Running Locally

### 1. Configure Environment Variables
Copy `.env.example` to `.env` (never commit `.env`!) and set your Neon PostgreSQL connection string plus optional LLM keys:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
- `DATABASE_URL=postgresql://USER:PASSWORD@HOST/neondb?sslmode=require`
- `CHROMA_DB_DIR=./rag/chroma_db`
- Optional for generative LLM phrasing in RAG chat/work-orders (offline local RAG synthesis works even without these keys): `GEMINI_API_KEY=...`, `GROQ_API_KEY=...`

### 2. Install Python Dependencies & Initialize Neon Database
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\pip install -e cv\fruit-vision --no-deps
.\.venv\Scripts\python.exe -c "from backend.database.db import db; db.init_schema_and_seed(); db.sync_operational_seed_data()"
```

### 3. Run Unified Backend (Port 8000) & React Frontend (Port 5173)
```powershell
# Terminal 1 — FastAPI Unified Gateway + Telemetry/RAG/ONNX CV
.\run_backend.bat

# Terminal 2 — React + Vite Dashboard
.\run_frontend.bat
```
API interactive Swagger docs are available at `http://localhost:8000/docs`. Frontend API URL is configured in `frontend/.env` (`VITE_API_BASE_URL` / Railway fallback).

---

## 6. Cloud Production & Local Verification Summary

**Live Unified Cloud Gateway (Railway + Neon PostgreSQL):** `https://agripulse-production-b71c44e1.up.railway.app` (`/docs`)
- Deployed via lightweight `Dockerfile` (`python:3.13-slim`, `requirements-cloud.txt` — CPU `onnxruntime` + `chromadb` ONNX + `scikit-learn` + `psycopg`), wired to Neon PostgreSQL (`DATABASE_URL`), **Gemini (`gemini-2.5-flash`)**, and **Groq (`openai/gpt-oss-120b`)**.
- **Closed-Loop Cross-Subsystem Coupling:** `/api/v1/telemetry/ingest`, `/predict`, **Model 3 Hybrid Physics-Informed RUL (`/rul` & `/api/v1/pumps/{pump_id}/rul`)**, `/api/v1/crop-scan`, `/ai/chat`, `/ai/work-order`, Neon alerts/work orders, and `/api/v1/system/coupling` share one unified causal buffer, live ESP32 Track B environmental cache (`soil_moisture_pct`, `air_temp_c`, `air_humidity_pct`, `is_raining`), and cross-domain alerting loop.
- Verified Live Cloud Endpoints: `/health` (`200 HEALTHY`, `version 3.0.0`, `neonPostgres: connected`, `cvLeafVisionONNX: ready`, `cvFruitRipenessONNX: ready`), `/api/v1/pumps` (`6` pumps), `/predict`, `/rul` (A7madBe7iry Model 3 `machine_rul.py` integrated with shared buffer, fixed `sensor_13` stagnation, 6-subsystem breakdown, and P10/P50/P90), `/ai/work-order` (`llm_generated: true`), `/ai/chat` (enriched with Model 3 RUL, ESP32 field telemetry, and latest CV scan), `/api/v1/crop-scan`, and `/api/v1/system/coupling`.

All verification commands below were executed on the final workspace state:

| Suite / Check | Command | Observed Result |
| :--- | :--- | :--- |
| **Unified System Integration Suite** | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_unified_system.py -v` | **`8 passed`** (ML warmup, `sensor_13` stagnation, live RAG chat & LOTO WO, Correlator, Neon + Gateway `/predict`, `LeafVision` & `FruitRipeness` ONNX scans, Model 3 `/rul` shared buffer & 6-subsystem breakdown, and full closed-loop Hardware -> ML -> CV -> Coupling verification) |
| **FruitVision Package Unit Tests** | `.\.venv\Scripts\python.exe -m pytest cv\fruit-vision\tests -q` | **`22 passed in 30.51s`** |
| **ML Adversarial Stress Suite** | `.\.venv\Scripts\python.exe ml\scripts\stress_test_suite.py` | **All 4 stress tests passed** (`3.72 ms/req` over 650 inferences; 0 false stagnation alarms) |
| **Event 6 Historical Replay** | `.\.venv\Scripts\python.exe ml\scripts\replay_event6.py` | **PASSED** (`WARNING` Min 114 -> `CRITICAL` Min 125, `RUL=14h`, Sensor=`sensor_13`) |
| **Frontend Production Build** | `cd frontend && npm run build` | **Built cleanly in `10.61s`** with `VITE_AI_SERVICE_URL=https://agripulse-production-b71c44e1.up.railway.app` |

---

## 7. Remaining Field Hardware & Dataset Items

1. **Physical ESP32 Calibration & Benchtop Testing:** Firmware/hardware assembly (`ADXL345` I2C addresses `0x53` & `0x1D`, `ACS712` zero-current offset calibration, `YF-S201B` pulse factor) must be calibrated on the physical 12V benchtop rig when flashing the ESP32 to stream live packets to `POST /api/v1/telemetry/ingest` or `/api/v1/predict`.
2. **Tree Fruit-Count Task (`fruiting`):** `cv/fruit-vision/configs/fruiting.yaml` (`non_fruiting` vs `fruiting` citrus trees) remains a configuration scaffold pending a tree-level citrus canopy dataset (e.g., CitDet); Leaf Pathology (38 classes) and Multi-Fruit Ripeness are fully trained and live on both local and Railway ONNX endpoints.
