"""Fake data (coloured circles) to test the PIPELINE ONLY. Says nothing about real accuracy."""
import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw


def draw(task: str, positive: bool, rng: random.Random) -> Image.Image:
    img = Image.new("RGB", (128, 128), tuple(rng.randint(60, 200) for _ in range(3)))
    d = ImageDraw.Draw(img)
    def blob(r: int, colour: tuple) -> None:
        x, y = rng.randint(r, 127 - r), rng.randint(r, 127 - r)
        d.ellipse((x - r, y - r, x + r, y + r), fill=colour)
    if task == "ripeness":
        blob(rng.randint(30, 45), (220, 40, 30) if positive else (40, 170, 40))
    else:
        for _ in range(40):
            blob(rng.randint(8, 16), (20, rng.randint(80, 160), 30))
        for _ in range(rng.randint(4, 8) if positive else 0):
            blob(8, (250, 140, 0))
    return img


def generate(root: Path, task: str, classes: list[str], groups: int = 20, per_group: int = 6) -> None:
    rng = random.Random(0)
    for label, name in enumerate(classes):
        for g in range(groups):
            folder = root / name / f"{name}_session{g:02d}"
            folder.mkdir(parents=True, exist_ok=True)
            for i in range(per_group):
                draw(task, bool(label), rng).save(folder / f"{i}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("data/synthetic"))
    args = parser.parse_args()
    generate(args.out / "ripeness", "ripeness", ["unripe", "ripe"])
    generate(args.out / "fruiting", "fruiting", ["non_fruiting", "fruiting"])
    print(f"Synthetic data written to {args.out}")
