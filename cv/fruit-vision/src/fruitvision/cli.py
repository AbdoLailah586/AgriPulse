"""Composition root. Heavy (training) imports are lazy so edge devices work without torch."""
import argparse
import json
import logging
import sys

from .core.config import load_config
from .core.errors import FruitVisionError
from .core.logging import setup_logging

log = logging.getLogger("fruitvision")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fruitvision")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "train", "evaluate", "export", "benchmark", "predict"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--config", required=True)
        if name == "predict":
            cmd.add_argument("--source", required=True, help="image, video, camera index or 'picamera'")
            cmd.add_argument("--model", help="default: <output_dir>/model.onnx")
            cmd.add_argument("--max-frames", type=int)
    return parser


def _predict(cfg, args) -> None:
    from itertools import islice

    from .alerts.manager import AlertManager
    from .camera.sources import IMAGE_EXTENSIONS, open_source
    from .inference.predictor import OnnxPredictor
    from .pipeline import run_pipeline

    predictor = OnnxPredictor(args.model or cfg.output_dir / "model.onnx")
    alerts = None
    if cfg.get("alert"):
        settings = dict(cfg["alert"])
        if any(args.source.lower().endswith(e) for e in IMAGE_EXTENSIONS):
            settings.update(window=1, min_hits=1)       # a single photo cannot be smoothed
        alerts = AlertManager(predictor.meta["threshold"], **settings)
    for line in run_pipeline(predictor, islice(open_source(args.source), args.max_frames), alerts):
        print(line, flush=True)


def _run(args) -> None:
    cfg = load_config(args.config)
    if args.command == "predict":
        _predict(cfg, args)
        return
    if args.command == "prepare":
        from .data.prepare import prepare as action
    elif args.command == "train":
        from .training.trainer import train as action
    elif args.command == "evaluate":
        from .evaluation.evaluate import evaluate as action
    elif args.command == "export":
        from .export.onnx_export import export_onnx as action
    else:
        from .benchmarking.benchmark import benchmark as action
    result = action(cfg)
    if result is not None:
        print(json.dumps(result, indent=2))


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    try:
        _run(_parser().parse_args(argv))
    except FruitVisionError as exc:
        log.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
