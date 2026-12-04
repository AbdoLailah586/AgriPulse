# AgriPulse System Audit & Engineering Reconciliation Report

> **Scope:** Cross-team verification across Machine Learning (`tasneem33355/AgriPulse` + `ml/`), Computer Vision (`fruit-vision` + Colab notebooks), Embedded Hardware (`AgriPulse_Hardware_Wiring_and_Flow_Report.pdf` + `Hardware_Team_Reference.md` + `Hardware_Procurement_Report.md`), Backend Gateway (`backend/`), Database (`Neon PostgreSQL`), and Frontend (`frontend/`).

---

## 1. Hardware Split: What Hardware Runs ML vs. What Hardware Runs Computer Vision?

| Subsystem / Track | Physical Hardware Components | Interface / Pin | Target Signal / Model Input |
| :--- | :--- | :--- | :--- |
| **Shared Edge Controller & Power** | ESP32 DevKit V1 (30-Pin), S-60-12 (12V 5A PSU), LM2596 Buck (5.0V rail), ADS1115 (16-bit I2C ADC `0x48`) | I2C `GPIO 21 (SDA)` / `GPIO 22 (SCL)` | Power, Wi-Fi HTTPS transport, clean analog digitization |
| **Track A: Machine Learning (Pump Predictive Maintenance)** | 1. **ADXL345 #1** (Motor Bearing Vibration)<br>2. **ADXL345 #2** (Coupling Guard Vibration)<br>3. **ACS712 20A** (Pump Current via ADS1115 `A0`)<br>4. **DS18B20** (Motor Bearing Temp)<br>5. **YF-S201B Flow Meter** + **AD20P 12V Pump**<br>6. *(Optional Industrial)* G1/4 Pressure (`sensor_48`), Optical Tachometer (`sensor_04`) | 1. I2C `0x53`<br>2. I2C `0x1D`<br>3. Analog -> `ADS1115 A0`<br>4. 1-Wire `GPIO 4` (+4.7k pull-up)<br>5. `GPIO 34` (via 10k:10k divider) | `sensor_00` (Motor Vib)<br>`sensor_13` (Coupling Vib)<br>`sensor_05` (Current A)<br>`sensor_40` (Bearing Temp)<br>`sensor_28` (Flow Proxy)<br>*(`sensor_04`/`sensor_11` proxied in `prototype` mode)* |
| **Track B: Computer Vision + Agro-Hydraulic Correlator** | 1. **Mobile / Laptop Camera** (0 EGP via Browser `FieldVisionPage` Live Camera / Upload)<br>2. **Capacitive Soil Moisture v1.2**<br>3. **DHT22 Air Temp & Humidity**<br>4. **Raindrop Sensor Module**<br>5. **YF-S201B Pump Flow (`sensor_28`)** *(Shared bridge)* | 1. Browser WebRTC -> `POST /api/v1/crop-scan`<br>2. Analog -> `ADS1115 A1`<br>3. Digital `GPIO 32`<br>4. Analog -> `ADS1115 A2`<br>5. Shared ML telemetry | Leaf/crop RGB image -> ONNX Vision CNN (`PlantVillage` Leaf Pathology + `FruitVision` Ripeness) + Decision-Tree Correlator (Pump Fault vs. Fungal Pest vs. Rain) |

---

## 2. Critical Discrepancies Found & How They Were Resolved

### A. Hardware Plan Drift Across Documents
1. **`ADXL345` vs `MPU6050`:** `Hardware_Procurement_Report.md` swapped `ADXL345` for `MPU6050` due to supplier stock, while `AgriPulse_Hardware_Wiring_and_Flow_Report.pdf` (v3.0) and `AgriPulse — محاكاة التوصيلات.html` use **2x ADXL345** (`0x53` & `0x1D`). Firmware/backend accepts standard acceleration RMS on `sensor_00` & `sensor_13` regardless of whether ADXL345 or MPU6050 supplies the I2C RMS values.
2. **Missing `sensor_04` (RPM), `sensor_11` (Phase B Current), and `sensor_48` (G1/4 Pressure) on 12V Benchtop Rig:**
   - The v3.0 wiring report dropped the `G1/4` pressure transducer and has no optical tachometer (`sensor_04`) or 2nd phase current (`sensor_11`).
   - Meanwhile `pump_engine_strict.pkl` requires all 7 Core sensors (`00, 04, 05, 11, 13, 28, 40`).
   - **Resolution:** `ml/src/ml_schemas.py` makes `sensor_04`, `sensor_11`, and `sensor_48` optional/auto-proxied, and `mode="prototype"` routes 12V benchtop data cleanly without false stagnation alarms on `sensor_04`/`sensor_11`.
3. **`sensor_28` Semantic Divergence:** In the original IBM dataset (`tasneem_repo/app/diagnostics.py`), `sensor_28` was Stage-2 Impeller Speed (~1055 CPM), whereas the hardware wiring report maps `sensor_28` to **YF-S201B Water Flow (L/min)**. Both behave identically as delivery performance indicators (dropping during cavitation/blockage), and diagnostics + FMEA rules handle both cleanly.

### B. Machine Learning & RAG Audit (`tasneem33355/AgriPulse` + Railway)
1. **Sensor Stagnation False Positives & Missed `sensor_13`:**
   - Original `app/diagnostics.py` checked `curr_val == 0.0` ONLY on `("sensor_04", "sensor_05", "sensor_28")`, missing `sensor_13` and `sensor_00` hard-zero dropouts, while flagging constant simulated values (`std_60 < 1e-4`) as dead sensors.
   - **Fixed in `ml/src/diagnostics_engine.py`:** Catches hard-zero dropouts across ALL active channels (`00, 05, 13, 28, 40`) while ignoring static/proxied channels (`04, 11`) in `prototype` mode, and detects sudden variance freeze (`std_10 < 1e-4` after active variance history).
2. **RAG Dependency & Fallback Bug:**
   - `tasneem_repo/requirements.txt` omitted `langchain-chroma`, `langchain-huggingface`, `chromadb`, and `sentence-transformers`, causing silent ChromaDB retrieval failures.
   - Original `rag_engine.py` returned raw Gemini error text if Gemini failed instead of falling through to Groq or local grounded FMEA synthesis.
   - **Fixed in `rag/rag_engine.py` & `rag/ingestion.py`:** Added native `chromadb` fallback + full LangChain Chroma support, fixed absolute path resolution (`rag/kb/fmea`, `rag/kb/manuals`, `rag/chroma_db`), and implemented clean `Gemini -> Groq -> Grounded Local RAG` fallback.
3. **Cold-Start 61-Minute Buffer Lock:**
   - Single-packet API tests from the dashboard stayed stuck in `INITIALIZING`.
   - **Fixed in `ml/src/realtime_engine.py` & `backend/main.py`:** Added buffer hydration from Neon PostgreSQL `sensor_telemetry` history plus live Weibull RUL estimation (`rul_hours`, `rul_window`).

### C. Computer Vision Audit (`fruit-vision` + Colab 1 & Colab 2 + Kaggle Dataset)
1. **Task Misalignment:**
   - Master Plan, Hardware Report (Soil Moisture + DHT22 + Raindrop), and `FieldVisionPage.jsx` require **Crop Leaf Disease & Water Stress Detection** linked to pump flow.
   - `fruit-vision (2)` implemented **Fruit Ripeness** (`unripe` vs `ripe` apple/banana/orange) and **Fruiting** (`non_fruiting` vs `fruiting`, zero data), with **no trained weights yet**.
   - Meanwhile, the CV team's two Colab notebooks trained **ResNet50 on DeepWeeds** (`93.81%` test acc) and **ResNet50 on PlantVillage** (`99.41%` test acc, 38 leaf disease classes), which directly serve crop health — but the `.pth` checkpoints stayed inside Colab and were never integrated.
2. **Dataset Flaw in `leftin/fruit-ripeness-unripe-ripe-and-rotten`:**
   - As documented in `fruit-vision/HANDOVER.md`, `ripe` samples are `Screen Shot ...` files while `unripe` samples are numbered `.jpg` files — creating domain/background leakage between classes, and only covering 3 fruits.
   - **Resolution:** Combined clean, multi-source ripeness datasets (`Carlosmg23/fruit-ripeness-12clases` + `darthraider/fruit-ripeness-detection-dataset`) alongside `PlantVillage` leaf disease training, exporting real ONNX models to `cv/models/` and integrating them directly into `POST /api/v1/crop-scan` with Grad-CAM/saliency region localization and the Agro-Hydraulic Correlator.

### D. Frontend <-> Backend Integration Bugs Fixed
1. `cropScanService.js` sent form key `image`, while `backend/main.py` expected `file` (fixed to accept both `file` and `image`).
2. `AIDiagnosticsPage.jsx` sent raw UI metrics instead of structured `/predict` attribution summary (`fmea_reference_file`), weakening FMEA matching.
3. `PredictiveIntelligencePage.jsx` sent out-of-distribution RPM (`2900`) and single unbuffered requests to Railway `/predict` without replay or Weibull/DB backing.
4. `MaintenancePage.jsx` did not invoke AI Work Order generation (`/ai/work-order`), and `backend/main.py` previously lacked database persistence (now wired to Neon PostgreSQL).
