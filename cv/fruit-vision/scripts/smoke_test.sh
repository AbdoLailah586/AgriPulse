#!/usr/bin/env bash
# End-to-end run of both tasks on synthetic data (offline, CPU).
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/make_synthetic_data.py
for task in ripeness fruiting; do
  cfg="artifacts/smoke/$task.yaml"
  mkdir -p artifacts/smoke
  python - "$task" "$cfg" <<'PY'
import sys, yaml
task, out = sys.argv[1:]
c = yaml.safe_load(open(f"configs/{task}.yaml"))
c.update(data_dir=f"data/synthetic/{task}", output_dir=f"artifacts/smoke/{task}")
# resnet18: MobileNetV3 BatchNorm (momentum 0.01) cannot settle in a tiny from-scratch run
c["model"] = {"arch": "resnet18", "pretrained": False}
c["preprocess"]["image_size"] = 96
c["train"].update(epochs=8, lr=0.002, batch_size=16, num_workers=0)
yaml.safe_dump(c, open(out, "w"))
PY
  for step in prepare train evaluate export benchmark; do
    python -m fruitvision.cli "$step" --config "$cfg"
  done
  python - "$task" <<'PY'
import json, sys
acc = json.load(open(f"artifacts/smoke/{sys.argv[1]}/evaluation.json"))["test"]["accuracy"]
sys.exit(0 if acc >= 0.9 else f"smoke model did not learn: test accuracy {acc:.2f}")
PY
  sample=$(find "data/synthetic/$task" -name '*.png' | sort | head -1)
  python -m fruitvision.cli predict --config "$cfg" --source "$sample"
done
