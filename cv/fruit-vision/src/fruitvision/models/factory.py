"""Backbones with a single-logit head."""
from torch import nn
from torchvision import models

from ..core.errors import ConfigError

ARCHS = ("mobilenet_v3_small", "mobilenet_v3_large", "efficientnet_b0", "resnet18")


def build_model(arch: str, pretrained: bool) -> nn.Module:
    if arch not in ARCHS:
        raise ConfigError(f"Unknown arch '{arch}'. Choose from {ARCHS}")
    model = getattr(models, arch)(weights="DEFAULT" if pretrained else None)
    if arch == "resnet18":
        model.fc = nn.Linear(model.fc.in_features, 1)
    else:
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, 1)
    return model


def head_of(model: nn.Module) -> nn.Module:
    return model.fc if hasattr(model, "fc") else model.classifier
