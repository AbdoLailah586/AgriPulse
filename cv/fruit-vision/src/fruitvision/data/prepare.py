import json
from collections import Counter
from pathlib import Path

from ..core.config import Config
from .dedup import merge_duplicates
from .manifest import write_manifest
from .scan import scan
from .split import group_split


def prepare(cfg: Config) -> dict:
    records, invalid = scan(Path(cfg["data_dir"]), cfg["classes"])
    records, pairs, conflicts = merge_duplicates(records, cfg["duplicate_distance"])
    records = group_split(records, cfg["split"], cfg["seed"])
    write_manifest(records, cfg.output_dir / "manifest.csv")
    dist = Counter((r.split, cfg["classes"][r.label]) for r in records)
    report = {"images": len(records), "invalid": invalid, "duplicate_pairs": pairs,
              "label_conflicts_dropped": conflicts,
              "distribution": {f"{s}/{c}": n for (s, c), n in sorted(dist.items())}}
    (cfg.output_dir / "data_report.json").write_text(json.dumps(report, indent=2))
    return report
