# fruit-vision

Two binary CNN classifiers (fruit ripeness, visible fruit on a tree), exported to ONNX.
A **modular monolith**: one package, one process, explicit module boundaries
(enforced by `tests/test_architecture.py`).

## Layout

    configs/                 one YAML per task
    src/fruitvision/
      core/                  config, errors, types, logging
      preprocessing/         the ONE preprocessing used everywhere
      data/                  scan, validate, dedup, group split, dataset
      models/                MobileNetV3 / EfficientNet-B0 / ResNet18
      training/              trainer, checkpoint
      evaluation/            metrics, threshold selection
      export/                ONNX export + parity check
      inference/             ONNX Runtime predictor (no torch)
      camera/                image / video / USB / Pi camera
      alerts/                smoothing + cooldown
      benchmarking/          latency, memory, size
      pipeline.py, cli.py    wiring
    scripts/                 synthetic data, smoke test
    tests/

## Install

    python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
    pip install -e ".[train,camera,dev]"

Edge device (inference only, no PyTorch): `pip install -e ".[camera]"`

## Train the ripeness model (one command)

    python run_ripeness.py
    python scripts/test_photos.py my_photos      # my_photos/{ripe,unripe}/*.jpg

## Verify

    pytest
    bash scripts/smoke_test.sh        # Linux / macOS / Colab / Git Bash

## Use with real data

    data/raw/ripeness/{unripe,ripe}/<group>/*.jpg
    data/raw/fruiting/{non_fruiting,fruiting}/<group>/*.jpg

`<group>` = same tree, video or capture session; it never crosses train/val/test.
Use the same group name in both classes if they share the source (e.g. tiles of one photo).

    fruitvision prepare   --config configs/ripeness.yaml
    fruitvision train     --config configs/ripeness.yaml
    fruitvision evaluate  --config configs/ripeness.yaml
    fruitvision export    --config configs/ripeness.yaml
    fruitvision benchmark --config configs/ripeness.yaml
    fruitvision predict   --config configs/ripeness.yaml --source photo.jpg

`--source` also accepts a video path, a camera index (`0`) or `picamera`.
Check `data_report.json` after `prepare` before training.

## Design decisions

- One output logit + `BCEWithLogitsLoss` (numerically stable binary loss, `pos_weight` for imbalance).
- Threshold is chosen on validation for a target precision, reported on test, stored in `model.json`.
- Preprocessing resizes without cropping, so fruit near the edges is kept.
- No hue augmentation: colour carries the ripeness signal.

## Limitations / not done yet

- No real model yet: synthetic data only proves the code runs.
- The fruiting model sees **visible** fruit only; hidden or tiny fruit is missed.
- No tiling for large tree photos and no CitDet converter yet.
- No per-fruit-type metrics yet.
- Classification only: no boxes, no counts.
- Pi camera, Jetson, CUDA and TensorRT are untested.
