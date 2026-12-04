import json

import numpy as np
import pytest
import torch
from PIL import Image

from fruitvision.cli import main
from fruitvision.data.dataset import ImageDataset
from fruitvision.data.manifest import read_manifest
from fruitvision.inference.predictor import OnnxPredictor
from fruitvision.models.factory import ARCHS, build_model
from fruitvision.preprocessing.image import load_image
from fruitvision.training.checkpoint import load_checkpoint


@pytest.mark.parametrize("arch", ARCHS)
def test_output_shape(arch):
    with torch.inference_mode():
        assert build_model(arch, False).eval()(torch.zeros(2, 3, 64, 64)).shape == (2, 1)


def test_dataset_loading(trained):
    cfg = trained[0]
    records = read_manifest(cfg.output_dir / "manifest.csv", "train")
    x, y = ImageDataset(records, OnnxPredictor(cfg.output_dir / "model.onnx").spec, augment=True)[0]
    assert x.shape == (3, 64, 64) and y.item() in (0.0, 1.0)


def test_export_matches_pytorch_on_real_images(trained):
    cfg, _, result = trained
    assert result["max_abs_diff"] < 1e-3
    predictor = OnnxPredictor(cfg.output_dir / "model.onnx")
    model, _ = load_checkpoint(cfg.output_dir / "best.pt")
    records = read_manifest(cfg.output_dir / "manifest.csv", "test")[:3]
    batch = np.concatenate([predictor.preprocess(load_image(r.path)) for r in records])
    with torch.inference_mode():
        expected = model(torch.from_numpy(batch)).numpy()
    actual = predictor.session.run(None, {"image": batch})[0]      # dynamic batch
    np.testing.assert_allclose(actual, expected, atol=1e-3)


def test_prediction_and_cli(trained, capsys, tmp_path):
    cfg, config_path, _ = trained
    image = tmp_path / "a.png"
    Image.new("RGB", (80, 80), (200, 30, 30)).save(image)
    assert main(["predict", "--config", str(config_path), "--source", str(image)]) == 0
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["label"] in ("ripe", "unripe", "uncertain") and 0 <= line["confidence"] <= 1
    assert main(["predict", "--config", str(config_path), "--source", "nope.jpg"]) == 1
