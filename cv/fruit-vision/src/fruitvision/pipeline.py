"""Application layer: wires inference, camera and alerts together."""
import json
import time
from dataclasses import asdict
from typing import Iterable, Iterator

from PIL import Image

from .alerts.manager import AlertManager
from .inference.decision import interpret
from .inference.predictor import OnnxPredictor


def run_pipeline(predictor: OnnxPredictor, frames: Iterable[Image.Image],
                 alerts: AlertManager | None = None) -> Iterator[str]:
    for index, frame in enumerate(frames):
        t0 = time.perf_counter()
        batch = predictor.preprocess(frame)
        t1 = time.perf_counter()
        logit = predictor.infer(batch)
        t2 = time.perf_counter()
        meta = predictor.meta
        prediction = interpret(logit, meta["classes"], meta["threshold"], meta["min_confidence"])
        confident = prediction.label != "uncertain"
        alerted = alerts.update(prediction.positive_probability if confident else 0.0) if alerts else False
        yield json.dumps({"frame": index, **asdict(prediction), "alert": alerted,
                          "preprocess_ms": round((t1 - t0) * 1000, 2),
                          "inference_ms": round((t2 - t1) * 1000, 2)})
