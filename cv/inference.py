"""
AgriPulse Unified Computer Vision ONNX Inference Engine.
Runs lightweight, zero-PyTorch ONNX Runtime inference for:
1. Crop Leaf Pathology & Stress Detection (`leaf_vision/model.onnx` — 38 PlantVillage classes)
2. Multi-Fruit Ripeness Classification (`ripeness/model.onnx` — unripe vs ripe)
Includes multi-patch ONNX spatial localization to produce real bounding boxes for UI overlays.
"""

import io
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import onnxruntime as ort
from PIL import Image

logger = logging.getLogger("agripulse.cv")

CV_DIR = Path(__file__).resolve().parent
LEAF_MODEL_DIR = CV_DIR / "models" / "leaf_vision"
RIPENESS_MODEL_DIR = CV_DIR / "models" / "ripeness"


def _preprocess_pil(img: Image.Image, size: int, mean: List[float], std: List[float]) -> np.ndarray:
    rgb = img.convert("RGB").resize((size, size), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    m = np.asarray(mean, dtype=np.float32).reshape(1, 1, 3)
    s = np.asarray(std, dtype=np.float32).reshape(1, 1, 3)
    arr = (arr - m) / s
    return np.transpose(arr, (2, 0, 1)).astype(np.float32)


def _softmax(logits: np.ndarray) -> np.ndarray:
    e = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
    return e / np.sum(e, axis=-1, keepdims=True)


def _sigmoid(x: float) -> float:
    return float(1.0 / (1.0 + np.exp(-x)))


def _format_plant_label(raw_label: str) -> Tuple[str, str, bool]:
    """Converts 'Tomato___Late_blight' into (crop_name, diagnosis_label, is_healthy)."""
    if "___" in raw_label:
        crop, cond = raw_label.split("___", 1)
    else:
        crop, cond = "Field Crop", raw_label
    crop_clean = crop.replace("_", " ").replace("(including sour)", "").strip()
    cond_clean = cond.replace("_", " ").strip()
    is_healthy = cond_clean.lower() == "healthy"
    display = f"{crop_clean} — {cond_clean}" if not is_healthy else f"{crop_clean} — Healthy Foliage"
    return crop_clean, display, is_healthy


class VisionEngine:
    """Lazy-loading ONNX Runtime inference manager for Leaf Pathology and Fruit Ripeness."""

    def __init__(self):
        self._sessions: Dict[str, Tuple[ort.InferenceSession, Dict[str, Any]]] = {}

    def _load(self, task: str, model_dir: Path) -> Optional[Tuple[ort.InferenceSession, Dict[str, Any]]]:
        if task in self._sessions:
            return self._sessions[task]
        onnx_path = model_dir / "model.onnx"
        meta_path = model_dir / "model.json"
        if not onnx_path.is_file() or not meta_path.is_file():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            self._sessions[task] = (sess, meta)
            logger.info(f"Loaded CV ONNX model '{task}' from {onnx_path}")
            return self._sessions[task]
        except Exception as e:
            logger.error(f"Failed loading ONNX model '{task}': {e}")
            return None

    def status(self) -> Dict[str, Any]:
        leaf_ok = (LEAF_MODEL_DIR / "model.onnx").is_file()
        ripe_ok = (RIPENESS_MODEL_DIR / "model.onnx").is_file()
        return {
            "leaf_model_ready": leaf_ok,
            "ripeness_model_ready": ripe_ok,
            "leaf_model_dir": str(LEAF_MODEL_DIR),
            "ripeness_model_dir": str(RIPENESS_MODEL_DIR),
        }

    def predict(self, image_bytes: bytes, task: str = "leaf") -> Dict[str, Any]:
        t0 = time.perf_counter()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        task = "ripeness" if task == "ripeness" else "leaf"
        model_dir = RIPENESS_MODEL_DIR if task == "ripeness" else LEAF_MODEL_DIR
        loaded = self._load(task, model_dir)

        if loaded is None:
            return {
                "task": task,
                "model_loaded": False,
                "model_attribution": f"Unloaded ({task})",
                "crop": "Crop Foliage" if task == "leaf" else "Orchard Fruit",
                "primary_label": "Model weights missing",
                "detections": [],
                "inference_latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        sess, meta = loaded
        prep = meta["preprocess"]
        size = int(prep["image_size"])
        mean = prep["mean"]
        std = prep["std"]
        input_name = sess.get_inputs()[0].name

        if task == "ripeness":
            batch = _preprocess_pil(img, size, mean, std)[None]
            logit = float(sess.run(None, {input_name: batch})[0][0, 0])
            prob_pos = _sigmoid(logit)
            classes = meta["classes"]
            thr = float(meta.get("threshold", 0.5))
            min_conf = float(meta.get("min_confidence", 0.6))
            pos_label = classes[1] if len(classes) > 1 else "ripe"
            neg_label = classes[0] if classes else "unripe"
            is_pos = prob_pos >= thr
            conf = prob_pos if is_pos else (1.0 - prob_pos)
            label = (pos_label if is_pos else neg_label) if conf >= min_conf else "uncertain"
            color = "#2E7D32" if label == "ripe" else ("#E7A944" if label == "unripe" else "#858A80")
            detections = [{
                "id": "det-1",
                "label": f"Fruit Ripeness: {label.upper()}",
                "confidence": round(conf * 100.0, 1),
                "severity": "MATURE" if label == "ripe" else "IMMATURE_OR_UNCERTAIN",
                "color": color,
                "box": {"x": 18, "y": 18, "width": 64, "height": 64},
            }]
            return {
                "task": "ripeness",
                "model_loaded": True,
                "model_attribution": f"FruitVision-{meta.get('arch', 'MobileNetV3')} ONNX",
                "crop": "Orchard Fruit (Apple / Banana / Mango)",
                "primary_label": label,
                "detections": detections,
                "inference_latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        # Multi-class Leaf Pathology + Spatial Multi-Patch Localization
        classes: List[str] = meta["classes"]
        w, h = img.size
        # 5 spatial views: full image + 4 overlapping quadrants
        regions = [
            ("full", (0, 0, w, h), {"x": 16, "y": 16, "width": 68, "height": 68}),
            ("top-left", (0, 0, int(w * 0.65), int(h * 0.65)), {"x": 6, "y": 6, "width": 54, "height": 54}),
            ("top-right", (int(w * 0.35), 0, w, int(h * 0.65)), {"x": 38, "y": 6, "width": 54, "height": 54}),
            ("bot-left", (0, int(h * 0.35), int(w * 0.65), h), {"x": 6, "y": 38, "width": 54, "height": 54}),
            ("bot-right", (int(w * 0.35), int(h * 0.35), w, h), {"x": 38, "y": 38, "width": 54, "height": 54}),
        ]
        batch = np.stack([_preprocess_pil(img.crop(crop_box), size, mean, std) for _, crop_box, _ in regions], axis=0)
        logits = sess.run(None, {input_name: batch})[0]
        probs = _softmax(logits)

        global_probs = probs[0]
        top_idx = int(np.argmax(global_probs))
        top_raw = classes[top_idx]
        top_conf = float(global_probs[top_idx])
        crop_name, top_display, is_healthy = _format_plant_label(top_raw)

        # Find best quadrant matching top diagnosis (or second distinct pathology)
        best_quad_idx = int(np.argmax(probs[1:, top_idx])) + 1
        primary_box = regions[best_quad_idx][2] if not is_healthy else regions[0][2]

        detections: List[Dict[str, Any]] = [{
            "id": "det-1",
            "label": top_display,
            "confidence": round(top_conf * 100.0, 1),
            "severity": "HEALTHY" if is_healthy else ("CRITICAL_PATHOLOGY" if top_conf > 0.75 else "MODERATE"),
            "color": "#2E7D32" if is_healthy else ("#D94C45" if top_conf > 0.75 else "#E7A944"),
            "box": primary_box,
        }]

        # Secondary pathology candidate if meaningful probability (> 12%)
        sorted_idxs = np.argsort(-global_probs)
        for rank_i in sorted_idxs[1:3]:
            sec_conf = float(global_probs[rank_i])
            if sec_conf >= 0.12:
                _, sec_display, sec_healthy = _format_plant_label(classes[int(rank_i)])
                sec_quad = int(np.argmax(probs[1:, int(rank_i)])) + 1
                detections.append({
                    "id": f"det-{len(detections) + 1}",
                    "label": sec_display,
                    "confidence": round(sec_conf * 100.0, 1),
                    "severity": "HEALTHY" if sec_healthy else "ELEVATED_STRESS",
                    "color": "#2E7D32" if sec_healthy else "#E7A944",
                    "box": regions[sec_quad][2],
                })
                break

        return {
            "task": "leaf",
            "model_loaded": True,
            "model_attribution": f"AgriPulse-LeafVision-{meta.get('arch', 'MobileNetV3-Large')} ONNX (PlantVillage 38-Class)",
            "crop": crop_name,
            "primary_label": top_raw,
            "detections": detections,
            "inference_latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }


vision_engine = VisionEngine()
