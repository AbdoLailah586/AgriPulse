"""Evaluate the ONNX model on your own photos: <folder>/<class name>/*.jpg"""
import argparse
from collections import Counter
from pathlib import Path

from fruitvision.core.errors import ImageDecodeError
from fruitvision.inference.predictor import OnnxPredictor
from fruitvision.preprocessing.image import load_image

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", default="artifacts/ripeness/model.onnx")
    args = parser.parse_args()
    predictor = OnnxPredictor(args.model)
    results: Counter = Counter()
    for actual in predictor.meta["classes"]:
        for path in sorted((args.folder / actual).glob("*")):
            if path.suffix.lower() not in EXTENSIONS:
                continue
            try:
                p = predictor.predict(load_image(path))
            except ImageDecodeError as exc:
                print(exc)
                continue
            results[actual, p.label] += 1
            if p.label != actual:
                print(f"WRONG {path.name}: actual={actual} predicted={p.label} ({p.confidence:.2f})")
    total = sum(results.values())
    if not total:
        raise SystemExit(f"No photos found in {args.folder}/<{'|'.join(predictor.meta['classes'])}>/")
    for (actual, predicted), n in sorted(results.items()):
        print(f"actual={actual:8s} predicted={predicted:9s} {n}")
    correct = sum(n for (a, p), n in results.items() if a == p)
    print(f"accuracy on your photos: {correct}/{total} = {correct / total:.1%}")


if __name__ == "__main__":
    main()
