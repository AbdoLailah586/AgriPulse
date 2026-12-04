import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]


@pytest.fixture(scope="session")
def trained(tmp_path_factory):
    """Tiny prepare -> train -> evaluate -> export run shared by tests."""
    from make_synthetic_data import generate

    from fruitvision.core.config import load_config
    from fruitvision.data.prepare import prepare
    from fruitvision.evaluation.evaluate import evaluate
    from fruitvision.export.onnx_export import export_onnx
    from fruitvision.training.trainer import train

    tmp = tmp_path_factory.mktemp("run")
    generate(tmp / "data", "ripeness", ["unripe", "ripe"], groups=8, per_group=3)
    values = yaml.safe_load((ROOT / "configs/ripeness.yaml").read_text())
    values.update(data_dir=str(tmp / "data"), output_dir=str(tmp / "out"))
    values["model"]["pretrained"] = False
    values["preprocess"]["image_size"] = 64
    values["train"].update(epochs=1, num_workers=0, batch_size=8)
    path = tmp / "config.yaml"
    path.write_text(yaml.safe_dump(values))
    cfg = load_config(path)
    prepare(cfg)
    train(cfg)
    evaluate(cfg)
    result = export_onnx(cfg)
    return cfg, path, result
