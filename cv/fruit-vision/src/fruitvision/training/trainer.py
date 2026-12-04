import csv
import logging
import os
import random

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from ..core.config import Config
from ..data.dataset import ImageDataset
from ..data.manifest import read_manifest
from ..models.factory import build_model, head_of
from ..preprocessing.image import PreprocessSpec

log = logging.getLogger(__name__)


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _run_epoch(model, loader, loss_fn, device, optimizer=None, frozen=False) -> tuple[float, float]:
    model.train(optimizer is not None)
    if frozen:                      # keep pretrained BatchNorm statistics while frozen
        model.eval()
        head_of(model).train()
    total, correct, n = 0.0, 0, 0
    with torch.set_grad_enabled(optimizer is not None):
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            logits = model(x).squeeze(1)
            loss = loss_fn(logits, y)
            if optimizer:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            total += loss.item() * len(y)
            correct += ((logits > 0).float() == y).sum().item()
            n += len(y)
    return total / n, correct / n


def train(cfg: Config) -> None:
    seed_everything(cfg["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"
    t, spec = cfg["train"], PreprocessSpec.from_dict(cfg["preprocess"])
    num_workers = 0 if os.name == "nt" else t["num_workers"]
    manifest = cfg.output_dir / "manifest.csv"
    train_records = read_manifest(manifest, "train")
    train_dl = DataLoader(ImageDataset(train_records, spec, augment=True), t["batch_size"],
                          shuffle=True, num_workers=num_workers)
    val_dl = DataLoader(ImageDataset(read_manifest(manifest, "val"), spec), t["batch_size"],
                        num_workers=num_workers)
    pretrained = cfg["model"]["pretrained"]
    model = build_model(cfg["model"]["arch"], pretrained).to(device)

    positives = sum(r.label for r in train_records)
    negatives = len(train_records) - positives
    pos_weight = torch.tensor(negatives / max(1, positives), device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.AdamW(model.parameters(), lr=t["lr"], weight_decay=t["weight_decay"])
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.3, patience=2)

    freeze_epochs = t["freeze_epochs"] if pretrained else 0
    best, stale = float("inf"), 0
    with (cfg.output_dir / "train_log.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["epoch", "train_loss", "train_acc", "val_loss", "val_acc", "lr"])
        for epoch in range(1, t["epochs"] + 1):
            frozen = epoch <= freeze_epochs
            model.requires_grad_(not frozen)
            head_of(model).requires_grad_(True)
            tr = _run_epoch(model, train_dl, loss_fn, device, optimizer, frozen)
            va = _run_epoch(model, val_dl, loss_fn, device)
            writer.writerow([epoch, *tr, *va, optimizer.param_groups[0]["lr"]])
            log.info("epoch %d train loss %.4f acc %.3f | val loss %.4f acc %.3f", epoch, *tr, *va)
            if not frozen:
                scheduler.step(va[0])
            if va[0] < best:
                best, stale = va[0], 0
                torch.save({"state_dict": model.state_dict(), "arch": cfg["model"]["arch"],
                            "classes": cfg["classes"], "preprocess": spec.to_dict()},
                           cfg.output_dir / "best.pt")
            elif not frozen:
                stale += 1
                if stale >= t["patience"]:
                    log.info("early stopping at epoch %d", epoch)
                    break
