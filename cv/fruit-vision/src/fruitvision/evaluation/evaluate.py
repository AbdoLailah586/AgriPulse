"""Pick the threshold on val, report on test (never the other way round)."""
import json
import logging

import numpy as np
import torch
from torch.utils.data import DataLoader

from ..core.config import Config
from ..data.dataset import ImageDataset
from ..data.manifest import read_manifest
from ..preprocessing.image import PreprocessSpec
from ..training.checkpoint import load_checkpoint
from .metrics import compute_metrics, select_threshold

log = logging.getLogger(__name__)


def _scores(model, records, spec, batch_size) -> tuple[np.ndarray, np.ndarray]:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = model.to(device)
    y, p = [], []
    with torch.inference_mode():
        for x, labels in DataLoader(ImageDataset(records, spec), batch_size):
            p += torch.sigmoid(model(x.to(device)).squeeze(1)).cpu().tolist()
            y += labels.int().tolist()
    model.cpu()
    return np.array(y), np.array(p)


def evaluate(cfg: Config) -> dict:
    model, ckpt = load_checkpoint(cfg.output_dir / "best.pt")
    spec = PreprocessSpec.from_dict(ckpt["preprocess"])
    manifest = cfg.output_dir / "manifest.csv"
    bs = cfg["train"]["batch_size"]
    y_val, p_val = _scores(model, read_manifest(manifest, "val"), spec, bs)
    threshold, met = select_threshold(y_val, p_val, cfg["threshold"]["target_precision"])
    if not met:
        log.warning("Target precision not reached on validation; using best-F1 threshold")
    y, p = _scores(model, read_manifest(manifest, "test"), spec, bs)
    report = {"target_precision_met_on_val": met, "test": compute_metrics(y, p, threshold)}
    (cfg.output_dir / "evaluation.json").write_text(json.dumps(report, indent=2))
    return report
