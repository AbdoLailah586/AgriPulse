import numpy as np
import pytest

from fruitvision.alerts.manager import AlertManager
from fruitvision.camera.sources import open_source
from fruitvision.core.errors import CameraError, ModelLoadError
from fruitvision.evaluation.metrics import compute_metrics, select_threshold
from fruitvision.inference.decision import interpret
from fruitvision.inference.predictor import OnnxPredictor

CLASSES = ["non_fruiting", "fruiting"]


def test_threshold_and_uncertain():
    assert interpret(3.0, CLASSES, 0.5, 0.6).label == "fruiting"
    assert interpret(-3.0, CLASSES, 0.5, 0.6).label == "non_fruiting"
    weak = interpret(0.1, CLASSES, 0.5, 0.6)
    assert weak.label == "uncertain" and sum(weak.probabilities.values()) == pytest.approx(1)
    assert interpret(-1000, CLASSES, 0.5, 0.6).positive_probability == 0


def test_select_threshold_and_confusion_matrix():
    y, p = np.array([0, 0, 1, 1]), np.array([0.1, 0.6, 0.7, 0.9])
    t, met = select_threshold(y, p, 0.99)
    assert met and 0.6 < t < 0.7
    assert compute_metrics(y, p, t)["confusion_matrix"] == {"tn": 2, "fp": 0, "fn": 0, "tp": 2}


def test_alert_needs_confirmation_and_cooldown():
    now, sent = [0.0], []
    alerts = AlertManager(0.5, window=3, min_hits=2, cooldown_seconds=10,
                          sink=sent.append, clock=lambda: now[0])
    assert not alerts.update(0.9)
    assert alerts.update(0.9)
    assert not alerts.update(0.9)          # cooling down
    now[0] = 11
    assert alerts.update(0.9)
    assert len(sent) == 2


def test_missing_and_corrupt_model(tmp_path):
    with pytest.raises(ModelLoadError):
        OnnxPredictor(tmp_path / "none.onnx")
    (tmp_path / "bad.onnx").write_bytes(b"junk")
    (tmp_path / "bad.json").write_text("{}")
    with pytest.raises(ModelLoadError):
        OnnxPredictor(tmp_path / "bad.onnx")


def test_unavailable_sources(tmp_path):
    with pytest.raises(CameraError):
        open_source(str(tmp_path / "missing.mp4"))
    with pytest.raises(CameraError):
        next(open_source("99"))
