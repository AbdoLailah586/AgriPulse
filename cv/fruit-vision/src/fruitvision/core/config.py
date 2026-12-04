from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .errors import ConfigError

REQUIRED = ("task", "classes", "data_dir", "output_dir", "seed", "split",
            "duplicate_distance", "model", "preprocess", "train", "threshold")


@dataclass(frozen=True)
class Config:
    values: dict[str, Any]

    def __getitem__(self, key: str) -> Any:
        return self.values[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    @property
    def output_dir(self) -> Path:
        return Path(self.values["output_dir"])


def load_config(path: str | Path) -> Config:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Config not found: {path}")
    values = yaml.safe_load(path.read_text()) or {}
    missing = [k for k in REQUIRED if k not in values]
    if missing:
        raise ConfigError(f"Missing config keys: {missing}")
    if len(values["classes"]) != 2:
        raise ConfigError("Exactly two classes are required")
    if abs(sum(values["split"].values()) - 1) > 1e-6:
        raise ConfigError("Split ratios must sum to 1")
    return Config(values)
