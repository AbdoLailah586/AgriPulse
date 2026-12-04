"""Scan <root>/<class>/[<group>/]image and validate labels and files."""
import logging
from pathlib import Path

from ..core.errors import DataError, ImageDecodeError
from ..preprocessing.image import load_image
from .manifest import Record

log = logging.getLogger(__name__)
EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def scan(root: Path, classes: list[str]) -> tuple[list[Record], list[str]]:
    if not root.is_dir():
        raise DataError(f"Data directory not found: {root}")
    found = {p.name for p in root.iterdir() if p.is_dir()}
    if found != set(classes):
        raise DataError(f"Class folders {sorted(found)} do not match config {sorted(classes)}")
    records, invalid, ungrouped = [], [], 0
    for label, name in enumerate(classes):
        for path in sorted((root / name).rglob("*")):
            if path.suffix.lower() not in EXTENSIONS:
                continue
            try:
                load_image(path)
            except ImageDecodeError:
                invalid.append(str(path))
                continue
            parts = path.relative_to(root / name).parts
            if len(parts) > 1:
                group = parts[0]        # same group name across classes = same tree/session
            else:
                group, ungrouped = f"{name}/{path.name}", ungrouped + 1
            records.append(Record(str(path), label, group))
    if ungrouped:
        log.warning("%d images have no group folder; leakage between related shots is possible", ungrouped)
    return records, invalid
