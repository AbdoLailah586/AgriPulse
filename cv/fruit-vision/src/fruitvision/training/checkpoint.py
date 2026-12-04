from pathlib import Path

import torch

from ..core.errors import ModelLoadError
from ..models.factory import build_model


def load_checkpoint(path: Path) -> tuple[torch.nn.Module, dict]:
    if not path.is_file():
        raise ModelLoadError(f"Checkpoint not found: {path}")
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    model = build_model(ckpt["arch"], pretrained=False)
    model.load_state_dict(ckpt["state_dict"])
    return model.eval(), ckpt
