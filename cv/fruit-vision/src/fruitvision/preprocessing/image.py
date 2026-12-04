"""Single source of truth for preprocessing (training, evaluation and edge inference)."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from ..core.errors import ImageDecodeError


@dataclass(frozen=True)
class PreprocessSpec:
    image_size: int
    mean: tuple[float, ...]
    std: tuple[float, ...]

    @classmethod
    def from_dict(cls, d: dict) -> "PreprocessSpec":
        return cls(int(d["image_size"]), tuple(d["mean"]), tuple(d["std"]))

    def to_dict(self) -> dict:
        return {"image_size": self.image_size, "mean": list(self.mean), "std": list(self.std)}


def load_image(path: str | Path) -> Image.Image:
    try:
        with Image.open(path) as img:
            return ImageOps.exif_transpose(img).convert("RGB")
    except Exception as exc:
        raise ImageDecodeError(f"Cannot decode image: {path} ({exc})") from exc


def to_array(img: Image.Image, spec: PreprocessSpec) -> np.ndarray:
    """RGB image -> normalized float32 CHW. Resizes without cropping so edge fruits survive."""
    size = (spec.image_size, spec.image_size)
    x = np.asarray(img.convert("RGB").resize(size, Image.BILINEAR), dtype=np.float32) / 255.0
    x = (x - np.array(spec.mean, np.float32)) / np.array(spec.std, np.float32)
    return x.transpose(2, 0, 1)
