import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from ..core.errors import DataError


@dataclass
class Record:
    path: str
    label: int
    group: str
    split: str = ""


def write_manifest(records: list[Record], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, [x.name for x in fields(Record)])
        writer.writeheader()
        writer.writerows(asdict(r) for r in records)


def read_manifest(path: Path, split: str | None = None) -> list[Record]:
    if not path.is_file():
        raise DataError(f"Manifest not found: {path}. Run 'prepare' first.")
    with path.open(newline="") as f:
        rows = [Record(r["path"], int(r["label"]), r["group"], r["split"]) for r in csv.DictReader(f)]
    return [r for r in rows if split is None or r.split == split]
