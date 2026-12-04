"""ONNX Runtime inference. Must not import torch: this runs on the edge device."""
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from ..core.errors import ModelLoadError
from ..core.types import Prediction
from ..preprocessing.image import PreprocessSpec, to_array
from .decision import interpret


class OnnxPredictor:
    def __init__(self, model_path: str | Path, providers: list[str] | None = None):
        path = Path(model_path)
        meta_path = path.with_suffix(".json")
        if not path.is_file() or not meta_path.is_file():
            raise ModelLoadError(f"Model or metadata missing: {path}, {meta_path}")
        providers = providers or ["CPUExecutionProvider"]
        unavailable = set(providers) - set(ort.get_available_providers())
        if unavailable:
            raise ModelLoadError(f"Execution providers not available here: {sorted(unavailable)}")
        try:
            self.meta = json.loads(meta_path.read_text())
            self.session = ort.InferenceSession(str(path), providers=providers)
        except Exception as exc:
            raise ModelLoadError(f"Cannot load model {path}: {exc}") from exc
        self.spec = PreprocessSpec.from_dict(self.meta["preprocess"])

    def preprocess(self, img: Image.Image) -> np.ndarray:
        return to_array(img, self.spec)[None]

    def infer(self, batch: np.ndarray) -> float:
        return float(self.session.run(None, {"image": batch})[0][0, 0])

    def predict(self, img: Image.Image) -> Prediction:
        return interpret(self.infer(self.preprocess(img)), self.meta["classes"],
                         self.meta["threshold"], self.meta["min_confidence"])
