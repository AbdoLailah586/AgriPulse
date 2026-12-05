"""
AgriPulse RAG & AI Maintenance Assistant Engine.
Provides:
1. Semantic retrieval over ChromaDB (ISO 10816-3, ANSI/HI 9.6, OEM Pump Manuals, FMEA specs).
2. Direct deterministic FMEA isolation (< 2ms) + ChromaDB semantic search + keyword fallback.
3. Interactive technical Q&A (ask_ai_assistant) with Gemini -> Groq -> Grounded Local RAG synthesis fallback.
4. Autonomous structured Work Order generation (generate_work_order) with LOTO checklists.
"""

import glob
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

logger = logging.getLogger("agripulse.rag")

RAG_DIR = Path(__file__).resolve().parent
ROOT_DIR = RAG_DIR.parent
load_dotenv(ROOT_DIR / ".env", override=False)
FMEA_DIR = RAG_DIR / "kb" / "fmea"
MANUALS_DIR = RAG_DIR / "kb" / "manuals"
DOCS_TSNEM_DIR = ROOT_DIR / "docs" / "tsnem"
DEFAULT_DB_DIR = RAG_DIR / "chroma_db"

DB_DIR = os.getenv("CHROMA_DB_DIR", str(DEFAULT_DB_DIR))
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

_embeddings = None
_vector_store = None
_retriever = None
_chroma_client = None
_chroma_collection = None
_llm = None
_cached_gemini_models: List[str] = []


def _read_env_key(names: List[str]) -> Optional[str]:
    for env_k in names:
        val = os.getenv(env_k)
        if val and val.strip():
            return val.strip().strip('"').strip("'")
    return None


def get_groq_api_key() -> Optional[str]:
    return _read_env_key(["GROQ_API_KEY", "groq_api_key", "GROQ_KEY"])


def get_gemini_api_key() -> Optional[str]:
    return _read_env_key(["GEMINI_API_KEY", "gemini_api_key", "GOOGLE_API_KEY", "google_api_key", "GEMINI_KEY"])


def get_available_gemini_models(api_key: str) -> List[str]:
    global _cached_gemini_models
    if _cached_gemini_models:
        return _cached_gemini_models

    discovered = []
    try:
        import requests
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        res = requests.get(url, timeout=8)
        excluded_tokens = ("tts", "image", "audio", "robotics", "computer-use", "embedding", "aqa", "live", "veo")
        if res.status_code == 200:
            for m in res.json().get("models", []):
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    name = m.get("name", "")
                    if name.startswith("models/"):
                        name = name[7:]
                    lower = name.lower()
                    if name and not any(tok in lower for tok in excluded_tokens):
                        discovered.append(name)
    except Exception as e:
        logger.warning(f"Could not fetch Gemini model list: {e}")

    if discovered:
        discovered.sort(key=lambda x: (
            0 if x in ("gemini-2.5-flash", "gemini-2.0-flash")
            else (1 if "flash" in x and "preview" not in x and "lite" not in x
            else (2 if "flash" in x else (3 if "pro" in x else 4)))
        ))
        _cached_gemini_models = discovered
        return _cached_gemini_models

    return [
        "gemini-2.0-flash",
        "gemini-1.5-flash-latest",
        "gemini-1.5-flash",
        "gemini-1.5-pro-latest",
    ]


def call_gemini_generate(prompt: str, system_prompt: str = "") -> Tuple[Optional[str], Optional[str]]:
    api_key = get_gemini_api_key()
    if not api_key:
        return None, "GEMINI_API_KEY is not configured."

    import requests
    models_to_try = get_available_gemini_models(api_key)
    combined_text = f"System Instructions:\n{system_prompt}\n\nTask / Question:\n{prompt}" if system_prompt else prompt
    payload = {
        "contents": [{"parts": [{"text": combined_text}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
    }
    headers = {"Content-Type": "application/json"}
    last_error = ""

    for model_name in models_to_try[:4]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            res = requests.post(url, json=payload, headers=headers, timeout=20)
            if res.status_code == 200:
                candidates = res.json().get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "").strip(), None
            else:
                last_error = f"Model {model_name} HTTP {res.status_code}: {res.text[:250]}"
                if res.status_code in (400, 403) and "API_KEY_INVALID" in res.text:
                    break
        except Exception as e:
            last_error = str(e)

    return None, last_error


def get_retriever():
    """Lazy-initializes LangChain Chroma retriever or returns None."""
    global _embeddings, _vector_store, _retriever
    if _retriever is not None:
        return _retriever

    if not os.path.exists(DB_DIR):
        logger.warning(f"ChromaDB directory '{DB_DIR}' not found.")
        return None

    try:
        from langchain_chroma import Chroma
        from langchain_huggingface import HuggingFaceEmbeddings

        if _embeddings is None:
            _embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

        _vector_store = Chroma(persist_directory=DB_DIR, embedding_function=_embeddings)
        _retriever = _vector_store.as_retriever(search_kwargs={"k": 4})
        return _retriever
    except Exception as e:
        logger.warning(f"LangChain Chroma retriever unavailable ({e}); trying native chromadb fallback.")
        return None


def _native_chroma_query(query_text: str, k: int = 4) -> List[Tuple[str, str]]:
    """Direct zero-LangChain query against ChromaDB collection when langchain_chroma is unavailable."""
    global _chroma_client, _chroma_collection
    if not os.path.exists(DB_DIR):
        return []
    try:
        import chromadb
        if _chroma_client is None:
            _chroma_client = chromadb.PersistentClient(path=DB_DIR)
            cols = _chroma_client.list_collections()
            if cols:
                _chroma_collection = cols[0]
        if _chroma_collection is None:
            return []
        res = _chroma_collection.query(query_texts=[query_text], n_results=k)
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        out: List[Tuple[str, str]] = []
        for doc, meta in zip(docs, metas):
            src = os.path.basename((meta or {}).get("source", "Technical Manual"))
            out.append((src, doc))
        return out
    except Exception as e:
        logger.warning(f"Native ChromaDB query skipped: {e}")
        return []


def _select_active_groq_model(api_key: str) -> str:
    """Prefers configured GROQ_MODEL if active on the account, otherwise picks the best active chat model."""
    preferred = os.getenv("GROQ_MODEL", GROQ_MODEL)
    try:
        import requests
        r = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=6,
        )
        if r.status_code == 200:
            skip = ("whisper", "orpheus", "prompt-guard", "safeguard", "guard")
            ids = [
                m["id"]
                for m in r.json().get("data", [])
                if m.get("active", True) and m.get("id") and not any(s in m["id"].lower() for s in skip)
            ]
            if preferred in ids:
                return preferred
            for cand in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
                if cand in ids:
                    return cand
            if ids:
                return ids[0]
    except Exception as e:
        logger.warning(f"Could not fetch Groq models list: {e}")
    return preferred


def get_llm():
    global _llm
    if _llm is not None:
        return _llm

    api_key = get_groq_api_key()
    if not api_key:
        return None

    try:
        from langchain_groq import ChatGroq
        model_id = _select_active_groq_model(api_key)
        _llm = ChatGroq(model=model_id, api_key=api_key, temperature=0.15, max_retries=2, timeout=30)
        return _llm
    except Exception as e:
        logger.warning(f"Failed to initialize ChatGroq: {e}")
        return None


SYSTEM_PROMPT = """You are AgriPulse, an expert Reliability & Predictive Maintenance Engineer for industrial centrifugal irrigation pumping systems.

You receive:
1. Operational telemetry, health index, and real-time diagnostic hypotheses.
2. Retrieved technical documentation (ISO 10816-3, ANSI/HI 9.6, FMEA manuals).
3. The maintenance technician's query or work order request.

GUIDELINES:
- Prioritize confirmed multi-sensor diagnostic evidence (e.g. coupling vibration vs. motor DE vibration vs. cavitation).
- Provide precise, actionable engineering recommendations with safety first (LOTO protocols).
- Distinguish confirmed symptoms from hypotheses. Never invent numbers not present in telemetry or standards.
- Ground advice in pump engineering standards (ISO 10816-3 Class II).
"""


def _build_search_query(user_query: str, diagnostics: Optional[Dict[str, Any]]) -> str:
    parts = [user_query]
    if diagnostics:
        summary = diagnostics.get("attribution_summary")
        if isinstance(summary, dict):
            parts.append(summary.get("hypothesis_title", ""))
            parts.append(summary.get("fault_category", ""))
            parts.append(summary.get("fmea_reference_file", ""))
        elif summary:
            parts.append(str(summary))

        for k in ("attributed_sensor", "status", "failureMode"):
            if diagnostics.get(k):
                parts.append(f"{k}: {diagnostics[k]}")
    return " ".join(p for p in parts if p).strip()


def _infer_fmea_files_from_context(user_query: str, diagnostics: Optional[Dict[str, Any]]) -> List[str]:
    """Maps query keywords and pump diagnostics to FMEA markdown filenames."""
    candidates: List[str] = []
    if diagnostics:
        summary = diagnostics.get("attribution_summary") or {}
        if isinstance(summary, dict) and summary.get("fmea_reference_file"):
            candidates.append(summary["fmea_reference_file"])

    text = f"{user_query} {json.dumps(diagnostics or {}, default=str)}".lower()
    keyword_map = [
        (["cavitation", "npsh", "suction", "clog", "flow", "pressure", "throttle", "sensor_28"], "fmea_hydraulic_cavitation_and_clogging.md"),
        (["bearing", "raceway", "spall", "lubrication", "grease", "temp", "thermal", "sensor_00", "sensor_40"], "fmea_centrifugal_pump_bearings.md"),
        (["coupling", "misalign", "spider", "axial", "sensor_13"], "fmea_coupling_misalignment_and_wear.md"),
        (["dry run", "prime", "air pocket", "seal"], "fmea_dry_running_and_loss_of_prime.md"),
        (["unbalance", "rotor", "1x"], "fmea_dynamic_rotor_unbalance.md"),
        (["current", "overload", "phase", "electrical", "voltage", "sensor_05", "sensor_11"], "fmea_motor_overload_and_electrical.md"),
        (["flatline", "decoupl", "stagnation", "zero variance"], "fmea_sensor_stagnation_and_decoupling.md"),
        (["looseness", "anchor", "bolt", "soft foot", "foundation"], "fmea_structural_foundation_looseness.md"),
    ]
    for kws, fname in keyword_map:
        if any(kw in text for kw in kws) and fname not in candidates:
            candidates.append(fname)
    return candidates


def retrieve_context_with_sources(
    sensor_diagnostics: Optional[Dict[str, Any]], user_query: str = ""
) -> Tuple[str, List[str]]:
    """
    Retrieves relevant FMEA specifications and ChromaDB vector chunks.
    Returns (formatted_context_str, list_of_source_filenames).
    """
    context_chunks: List[str] = []
    sources: List[str] = []

    # 1. FMEA direct lookup
    for fname in _infer_fmea_files_from_context(user_query, sensor_diagnostics)[:2]:
        fpath = FMEA_DIR / fname
        if fpath.is_file():
            try:
                content = fpath.read_text(encoding="utf-8")
                context_chunks.append(f"[FMEA Standard Reference: {fname}]\n{content[:2200]}")
                sources.append(fname)
            except Exception as e:
                logger.warning(f"Error reading FMEA file {fpath}: {e}")

    # 2. Vector DB retrieval (fast native ChromaDB ONNX retrieval first, LangChain fallback)
    search_text = _build_search_query(user_query, sensor_diagnostics)
    native_hits = _native_chroma_query(search_text, k=3)
    if native_hits:
        for idx, (src, doc) in enumerate(native_hits, 1):
            context_chunks.append(f"[Retrieved Manual Chunk {idx}: {src}]\n{doc}")
            if src not in sources:
                sources.append(src)
    else:
        retriever = get_retriever()
        if retriever:
            try:
                docs = retriever.invoke(search_text)
                for idx, doc in enumerate(docs[:3], 1):
                    src = os.path.basename(doc.metadata.get("source", "Technical Manual"))
                    context_chunks.append(f"[Retrieved Manual Chunk {idx}: {src}]\n{doc.page_content}")
                    if src not in sources:
                        sources.append(src)
            except Exception as e:
                logger.warning(f"LangChain Chroma query skipped: {e}")

    # 3. Keyword fallback across FMEA directory
    if not context_chunks and FMEA_DIR.is_dir():
        for fpath in sorted(FMEA_DIR.glob("*.md"))[:2]:
            content = fpath.read_text(encoding="utf-8")
            context_chunks.append(f"[FMEA Standard Reference: {fpath.name}]\n{content[:1500]}")
            sources.append(fpath.name)

    if not context_chunks:
        return "Standard ISO 10816-3 Class II & ANSI/HI 9.6 Centrifugal Pump Guidelines.", ["ISO-10816-3-2009.pdf"]

    return "\n\n".join(context_chunks), sources


def get_context_for_diagnostics(sensor_diagnostics: Optional[Dict[str, Any]], user_query: str = "") -> str:
    ctx, _ = retrieve_context_with_sources(sensor_diagnostics, user_query)
    return ctx


def _synthesize_grounded_fallback_answer(
    user_query: str,
    sensor_diagnostics: Optional[Dict[str, Any]],
    context_str: str,
    sources: List[str],
) -> str:
    """Produces a deterministic, citation-grounded technical answer when cloud LLM keys are absent."""
    diag = sensor_diagnostics or {}
    metrics = diag.get("metrics") or diag.get("current_readings") or {}
    vib = metrics.get("vibrationRms") or metrics.get("sensor_00")
    temp = metrics.get("casingTemp") or metrics.get("sensor_40")
    flow = metrics.get("flowRate") or metrics.get("sensor_28")
    press = metrics.get("dischargePressure") or metrics.get("sensor_48")
    status = diag.get("status", "MONITORED")
    failure_mode = (
        (diag.get("attribution_summary") or {}).get("hypothesis_title")
        or diag.get("failureMode")
        or "Telemetry & ISO 10816-3 Engineering Review"
    )

    lines = [
        f"### AgriPulse Grounded RAG Diagnostic Synthesis ({status})",
        f"- **Query**: {user_query}",
        f"- **Primary Diagnostic Context**: {failure_mode}",
    ]
    if vib is not None or temp is not None or flow is not None:
        telemetry_parts = []
        if vib is not None:
            zone = "Zone D (Trip > 7.1)" if float(vib) >= 7.1 else ("Zone C (Restricted >= 4.5)" if float(vib) >= 4.5 else "Zone A/B (Nominal)")
            telemetry_parts.append(f"Vibration={vib} mm/s [{zone}]")
        if temp is not None:
            telemetry_parts.append(f"Temp={temp}°C")
        if flow is not None:
            telemetry_parts.append(f"Flow={flow}")
        if press is not None:
            telemetry_parts.append(f"Pressure={press} bar")
        lines.append(f"- **Observed Telemetry**: {', '.join(telemetry_parts)}")
    if diag.get("rul_hours") is not None:
        lines.append(
            f"- **Model 3 RUL Projection**: {diag['rul_hours']}h"
            + (f" (Bottleneck: {diag['bottleneck_subsystem']})" if diag.get("bottleneck_subsystem") else "")
        )
    if diag.get("latest_crop_scan"):
        cs = diag["latest_crop_scan"]
        lines.append(f"- **Linked Crop Vision Scan**: {cs.get('diagnosis')} [{cs.get('correlation')}]")
    if diag.get("field_environment"):
        env = diag["field_environment"]
        lines.append(
            f"- **ESP32 Field Environment**: Soil={env.get('soil_moisture_pct')}%, "
            f"Air={env.get('air_temp_c')}°C / RH={env.get('air_humidity_pct')}%, Raining={env.get('is_raining')}"
        )

    lines.append(f"- **Grounded Knowledge Sources**: {', '.join(f'`{s}`' for s in sources)}")
    lines.append("")
    lines.append("#### Retrieved Engineering Guidance & Excerpts:")
    # Extract clean bullet sections from the first retrieved chunk
    excerpt_lines = [ln.strip() for ln in context_str.splitlines() if ln.strip() and not ln.startswith("[")][:12]
    lines.extend(excerpt_lines)
    lines.append("")
    lines.append("#### Mandatory Safety Protocol (LOTO):")
    lines.append("1. De-energize and lock out motor feeder breaker before mechanical inspection.")
    lines.append("2. Verify zero energy and depressurize suction/discharge isolation valves.")
    lines.append("\n*(Note: Synthesized directly from local ChromaDB & FMEA Knowledge Base; configure `GEMINI_API_KEY` or `GROQ_API_KEY` for conversational LLM phrasing.)*")
    return "\n".join(lines)


def ask_ai_assistant_with_meta(
    user_query: str,
    sensor_diagnostics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Conversational RAG Q&A returning answer, model attribution, provenance, and sources."""
    context_str, sources = retrieve_context_with_sources(sensor_diagnostics, user_query)
    diag_str = json.dumps(sensor_diagnostics or {}, ensure_ascii=False, indent=2, default=str)
    full_system = SYSTEM_PROMPT + f"\n\n[RETRIEVED KNOWLEDGE]\n{context_str}\n\n[LIVE TELEMETRY & DIAGNOSTICS]\n{diag_str}"

    # 1. Try Gemini if configured
    if get_gemini_api_key():
        gemini_resp, gemini_err = call_gemini_generate(prompt=user_query, system_prompt=full_system)
        if gemini_resp:
            return {
                "response": gemini_resp,
                "model": "gemini-flash",
                "data_provenance": "LIVE_RAG_GEMINI",
                "sources": sources,
            }
        logger.warning(f"Gemini unavailable ({gemini_err}); falling back to Groq/local RAG.")

    # 2. Try Groq if configured
    llm = get_llm()
    if llm:
        try:
            from langchain_core.prompts import ChatPromptTemplate
            prompt = ChatPromptTemplate.from_messages([
                ("system", SYSTEM_PROMPT + "\n\n[RETRIEVED KNOWLEDGE]\n{context}\n\n[LIVE TELEMETRY & DIAGNOSTICS]\n{diagnostics}"),
                ("human", "{query}"),
            ])
            resp = (prompt | llm).invoke({"context": context_str, "diagnostics": diag_str, "query": user_query})
            text = resp.content if hasattr(resp, "content") else str(resp)
            return {
                "response": text,
                "model": GROQ_MODEL,
                "data_provenance": "LIVE_RAG_GROQ",
                "sources": sources,
            }
        except Exception as e:
            logger.warning(f"Groq generation failed ({e}); using local grounded RAG synthesis.")

    # 3. Deterministic Grounded RAG Synthesis (100% uptime)
    return {
        "response": _synthesize_grounded_fallback_answer(user_query, sensor_diagnostics, context_str, sources),
        "model": "agripulse-local-rag-fmea-v1",
        "data_provenance": "LOCAL_CHROMA_FMEA_RAG",
        "sources": sources,
    }


def ask_ai_assistant(user_query: str, sensor_diagnostics: Optional[Dict[str, Any]] = None) -> str:
    return ask_ai_assistant_with_meta(user_query, sensor_diagnostics)["response"]


def generate_work_order(sensor_diagnostics: Dict[str, Any]) -> Dict[str, Any]:
    """Generates a structured Maintenance Work Order JSON payload using RAG + LLM or deterministic fallback."""
    pump_id = sensor_diagnostics.get("pump_id", "P-04")
    status = sensor_diagnostics.get("status", "WARNING")
    health_idx = sensor_diagnostics.get("health_index_pct", 65.0)
    attributed_sensor = sensor_diagnostics.get("attributed_sensor", "sensor_13")
    summary = sensor_diagnostics.get("attribution_summary") or {}

    fault_cat = summary.get("fault_category", "Mechanical Anomaly")
    hypo_title = summary.get("hypothesis_title", "Operational Deviation Detected")
    action = summary.get("recommended_primary_action", "Inspect physical pump components.")

    now_utc = datetime.now(timezone.utc)
    work_order_id = f"WO-{pump_id}-{now_utc.strftime('%Y%m%d%H%M')}"
    urgency = "CRITICAL — Immediate Inspection within 30m" if status == "CRITICAL" else "WARNING — Action within 2 hours"
    context_str, sources = retrieve_context_with_sources(sensor_diagnostics, f"{fault_cat} {hypo_title}")

    prompt_text = f"""Based on the pump failure diagnosis and standards below, generate a STRICT JSON object for an industrial work order.
Do not output markdown code blocks or explanations, ONLY pure JSON.

Asset: Centrifugal Irrigation Pump ({pump_id})
Status: {status} (Health Index: {health_idx}%)
Diagnosed Issue: {fault_cat} - {hypo_title}
Primary Sensor: {attributed_sensor}
Context: {context_str}

Required JSON keys:
{{
  "work_order_id": "{work_order_id}",
  "pump_id": "{pump_id}",
  "urgency": "{urgency}",
  "failure_diagnosis": "<specific diagnosis>",
  "standards_reference": "<e.g. ISO 10816-3 / ANSI HI 9.6>",
  "immediate_mitigation": ["<step 1>", "<step 2>"],
  "loto_safety_steps": ["<step 1>", "<step 2>"],
  "inspection_checklist": ["<check 1>", "<check 2>", "<check 3>"],
  "required_parts_and_tools": ["<part 1>", "<tool 1>"],
  "estimated_downtime_hours": <number>
}}
"""

    def _clean_and_parse(raw_text: str) -> Dict[str, Any]:
        clean_json = raw_text.strip()
        for fence in ("```json", "```"):
            if clean_json.startswith(fence):
                clean_json = clean_json[len(fence) :]
        if clean_json.endswith("```"):
            clean_json = clean_json[:-3]
        parsed = json.loads(clean_json.strip())
        parsed["work_order_id"] = work_order_id
        parsed["generated_at"] = now_utc.isoformat()
        parsed["llm_generated"] = True
        return parsed

    if get_gemini_api_key():
        try:
            gem_res, _ = call_gemini_generate(
                prompt=prompt_text,
                system_prompt="You generate strict industrial JSON maintenance work orders. Output ONLY pure valid JSON.",
            )
            if gem_res:
                return _clean_and_parse(gem_res)
        except Exception as e:
            logger.warning(f"Gemini work order generation failed: {e}")

    llm = get_llm()
    if llm:
        try:
            resp = llm.invoke(prompt_text)
            raw = resp.content if hasattr(resp, "content") else str(resp)
            return _clean_and_parse(raw)
        except Exception as e:
            logger.warning(f"Groq work order generation failed: {e}")

    return {
        "work_order_id": work_order_id,
        "pump_id": pump_id,
        "generated_at": now_utc.isoformat(),
        "urgency": urgency,
        "failure_diagnosis": f"{fault_cat}: {hypo_title}",
        "standards_reference": f"ISO 10816-3 Class II / ANSI-HI 9.6 ({', '.join(sources)})",
        "immediate_mitigation": [
            f"Reduce operational load / throttle VFD on {pump_id} if vibration or temperature continues to climb.",
            action,
        ],
        "loto_safety_steps": [
            "1. De-energize and lock out motor feeder circuit breaker (LOTO protocol).",
            "2. Verify zero-voltage across stator leads using calibrated multimeter.",
            "3. Close and lock suction and discharge isolation valves; bleed casing pressure.",
        ],
        "inspection_checklist": [
            f"1. Visually and instrumentally inspect {attributed_sensor} mounting point and cabling.",
            "2. Rotate pump shaft 360 degrees by hand to check for binding or bearing roughness.",
            "3. Verify hold-down bolt torques and flexible coupling spider element condition.",
            "4. Measure bearing housing surface temperature with calibrated IR pyrometer.",
        ],
        "required_parts_and_tools": [
            "Reverse dial indicator set / Laser alignment tool",
            "Calibrated torque wrench (M12/M16 grade 8.8)",
            "Replacement elastomeric spider insert / SKF 6312 C3 bearing kit & EP2 grease",
        ],
        "estimated_downtime_hours": 2.5 if status == "CRITICAL" else 1.5,
        "llm_generated": False,
    }
