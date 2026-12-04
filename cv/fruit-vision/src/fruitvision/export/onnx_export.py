"""Export checkpoint to ONNX, check it, compare with PyTorch, write metadata sidecar."""
import json

import numpy as np
import onnx
import onnxruntime as ort
import torch

from ..core.config import Config
from ..core.errors import FruitVisionError
from ..training.checkpoint import load_checkpoint

OPSET = 18
TOLERANCE = 1e-3


def export_onnx(cfg: Config) -> dict:
    model, ckpt = load_checkpoint(cfg.output_dir / "best.pt")
    size = ckpt["preprocess"]["image_size"]
    path = cfg.output_dir / "model.onnx"
    torch.onnx.export(model, (torch.randn(2, 3, size, size),), str(path), input_names=["image"],
                      output_names=["logit"], opset_version=OPSET, dynamo=True, external_data=False,
                      dynamic_shapes=({0: torch.export.Dim("batch")},), verbose=False)
    onnx.checker.check_model(str(path))

    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    x = torch.randn(4, 3, size, size, generator=torch.Generator().manual_seed(0))
    with torch.inference_mode():
        expected = model(x).numpy()
    diff = float(np.abs(session.run(None, {"image": x.numpy()})[0] - expected).max())
    if diff > TOLERANCE:
        raise FruitVisionError(f"ONNX output differs from PyTorch by {diff}")

    evaluation = cfg.output_dir / "evaluation.json"
    if not evaluation.is_file():
        raise FruitVisionError("Run 'evaluate' before 'export' (the threshold is needed)")
    metadata = {"task": cfg["task"], "classes": ckpt["classes"], "preprocess": ckpt["preprocess"],
                "threshold": json.loads(evaluation.read_text())["test"]["threshold"],
                "min_confidence": cfg["threshold"]["min_confidence"],
                "input": ["batch", 3, size, size], "output": ["batch", 1], "output_type": "logit",
                "opset": OPSET}
    path.with_suffix(".json").write_text(json.dumps(metadata, indent=2))
    return {"model": str(path), "max_abs_diff": diff}
