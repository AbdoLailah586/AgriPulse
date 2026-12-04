"""Build data/raw/ripeness/{unripe,ripe}/<group>/ from the Kaggle 'leftin' dataset.

Rules (from the file listing):
- use one copy only (the nested dataset/dataset folder repeats the outer one)
- 'fresh*' folders -> ripe; keep un-augmented 'Screen Shot' originals; rotten is ignored
- unripe: keep numbered originals (N.jpg); drop aug_* files (their source is unknown)
- group = capture minute (ripe) or block of 20 consecutive numbers (unripe). Heuristic.
"""
import argparse
import re
import shutil
from collections import Counter
from pathlib import Path

RIPE = {"freshapples": "apple", "freshbanana": "banana", "freshoranges": "orange"}
UNRIPE = {"unripe apple": "apple", "unripe banana": "banana", "unripe orange": "orange"}
SCREENSHOT = re.compile(r"^Screen Shot (\d{4}-\d{2}-\d{2}) at (\d{1,2})\.(\d{2})\.\d{2}.*([AP]M)", re.I)


def find_dataset(root: Path) -> Path:
    candidates = [p for p in [root, *root.rglob("dataset")] if (p / "train").is_dir() and (p / "test").is_dir()]
    if not candidates:
        raise SystemExit(f"No folder with train/ and test/ under {root}")
    return min(candidates, key=lambda p: len(p.parts))      # the outer copy


def plan(dataset: Path) -> list[tuple[Path, str, str, str]]:
    """Returns (source, class, group, new file name)."""
    items = []
    for split in ("train", "test"):
        for folder, fruit in RIPE.items():
            for path in sorted((dataset / split / folder).glob("*")):
                match = SCREENSHOT.match(path.name)         # augmented names have a prefix
                if match:
                    date, hour, minute, half = match.groups()
                    group = f"{fruit}__ripe_{date}_{hour}{minute}{half}"
                    items.append((path, "ripe", group, f"{split}_{path.name}"))
        for folder, fruit in UNRIPE.items():
            for path in sorted((dataset / split / folder).glob("*")):
                if path.stem.isdigit():
                    group = f"{fruit}__unripe_{split}_{int(path.stem) // 20:03d}"
                    items.append((path, "unripe", group, f"{split}_{path.name}"))
    return items


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="kagglehub download path")
    parser.add_argument("--out", type=Path, default=Path("data/raw/ripeness"))
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"{args.out} already exists; delete it first")
    items = plan(find_dataset(args.source))
    for source, label, group, name in items:
        target = args.out / label / group
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target / name)
    counts = Counter((label, group.split("__")[0]) for _, label, group, _ in items)
    for (label, fruit), n in sorted(counts.items()):
        print(f"{label:7s} {fruit:7s} {n}")
    print("total", len(items), "| groups", len({g for _, _, g, _ in items}))
    if len(counts) != 6:
        print("WARNING: expected 6 class/fruit combinations; check the folders")


if __name__ == "__main__":
    main()
