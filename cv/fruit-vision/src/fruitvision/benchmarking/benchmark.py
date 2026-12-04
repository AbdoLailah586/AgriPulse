"""CPU latency of PyTorch vs ONNX Runtime (batch 1), each measured in this process."""
import json
import os
import platform
import threading
import time

import numpy as np
import psutil

from ..core.config import Config
from ..inference.predictor import OnnxPredictor


def _measure(run, runs: int, warmup: int = 5) -> dict:
    for _ in range(warmup):
        run()
    process, peak, done = psutil.Process(), [0], threading.Event()

    def sample() -> None:
        while not done.is_set():
            peak[0] = max(peak[0], process.memory_info().rss)
            done.wait(0.01)

    sampler = threading.Thread(target=sample)
    sampler.start()
    cpu0, wall0, times = time.process_time(), time.perf_counter(), []
    for _ in range(runs):
        start = time.perf_counter()
        run()
        times.append((time.perf_counter() - start) * 1000)
    cpu, wall = time.process_time() - cpu0, time.perf_counter() - wall0
    done.set()
    sampler.join()
    return {"mean_ms": float(np.mean(times)), "p95_ms": float(np.percentile(times, 95)),
            "inference_fps": 1000 / float(np.mean(times)),
            "peak_process_rss_mb": peak[0] / 1e6,
            "cpu_percent_of_machine": 100 * cpu / wall / (os.cpu_count() or 1)}


def benchmark(cfg: Config, runs: int = 100) -> dict:
    import torch

    from ..training.checkpoint import load_checkpoint

    onnx_path = cfg.output_dir / "model.onnx"
    predictor = OnnxPredictor(onnx_path)
    size = predictor.spec.image_size
    x = np.random.default_rng(0).standard_normal((1, 3, size, size)).astype(np.float32)
    model, _ = load_checkpoint(cfg.output_dir / "best.pt")
    tensor = torch.from_numpy(x)

    def run_torch() -> None:
        with torch.inference_mode():
            model(tensor)

    report = {"machine": platform.platform(), "cpu_count": os.cpu_count(), "runs": runs,
              "note": "RSS includes both runtimes; run on the target device for real numbers.",
              "onnxruntime_cpu": _measure(lambda: predictor.infer(x), runs),
              "pytorch_cpu": _measure(run_torch, runs),
              "onnx_size_mb": onnx_path.stat().st_size / 1e6,
              "checkpoint_size_mb": (cfg.output_dir / "best.pt").stat().st_size / 1e6}
    (cfg.output_dir / "benchmark.json").write_text(json.dumps(report, indent=2))
    return report
