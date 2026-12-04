"""
Trains AgriPulse Leaf Pathology & Crop Health Classifier (38 PlantVillage classes)
using GPU-accelerated transfer learning (MobileNetV3-Large), evaluates on held-out
test split, exports ONNX + model.json metadata to cv/models/leaf_vision/.
"""

import io
import json
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import pandas as pd
import torch
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

ROOT_DIR = Path(__file__).resolve().parents[2]
PV_DIR = ROOT_DIR / "cv" / "data" / "plantvillage_parquet"
OUT_DIR = ROOT_DIR / "cv" / "models" / "leaf_vision"

PLANTVILLAGE_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___healthy",
    "Blueberry___healthy",
    "Cherry_(including_sour)___Powdery_mildew",
    "Cherry_(including_sour)___healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn_(maize)___Common_rust_",
    "Corn_(maize)___Northern_Leaf_Blight",
    "Corn_(maize)___healthy",
    "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
    "Orange___Haunglongbing_(Citrus_greening)",
    "Peach___Bacterial_spot",
    "Peach___healthy",
    "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Raspberry___healthy",
    "Soybean___healthy",
    "Squash___Powdery_mildew",
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
]

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
IMG_SIZE = 224


class ParquetLeafDataset(Dataset):
    def __init__(self, df: pd.DataFrame, transform):
        self.images = df["image"].tolist()
        self.labels = df["label"].astype(int).tolist()
        self.transform = transform

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, idx: int):
        item = self.images[idx]
        raw = item["bytes"] if isinstance(item, dict) else item
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        return self.transform(img), self.labels[idx]


def train_and_export(epochs: int = 3, batch_size: int = 64) -> dict:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[LeafVision] Training on device: {device}")

    train_df = pd.concat(
        [
            pd.read_parquet(PV_DIR / "train-00000-of-00002.parquet"),
            pd.read_parquet(PV_DIR / "train-00001-of-00002.parquet"),
        ],
        ignore_index=True,
    )
    test_df = pd.read_parquet(PV_DIR / "test-00000-of-00001.parquet")

    # Carve deterministic 10% validation split from train_df
    rng = np.random.default_rng(42)
    perm = rng.permutation(len(train_df))
    val_n = int(len(train_df) * 0.1)
    val_sub = train_df.iloc[perm[:val_n]].reset_index(drop=True)
    tr_sub = train_df.iloc[perm[val_n:]].reset_index(drop=True)
    print(f"[LeafVision] Split -> train={len(tr_sub)}, val={len(val_sub)}, test={len(test_df)}")

    train_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(15),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])

    tr_loader = DataLoader(ParquetLeafDataset(tr_sub, train_tf), batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(ParquetLeafDataset(val_sub, eval_tf), batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(ParquetLeafDataset(test_df, eval_tf), batch_size=batch_size, shuffle=False, num_workers=0)

    model = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.DEFAULT)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(PLANTVILLAGE_CLASSES))
    model = model.to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    best_val_acc = 0.0
    best_path = OUT_DIR / "best.pt"

    for ep in range(1, epochs + 1):
        model.train()
        tr_loss, tr_ok, tr_n = 0.0, 0, 0
        for x, y in tr_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(x)
                loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            tr_loss += loss.item() * len(y)
            tr_ok += (logits.argmax(dim=1) == y).sum().item()
            tr_n += len(y)

        model.eval()
        val_ok, val_n = 0, 0
        with torch.inference_mode():
            for x, y in val_loader:
                x, y = x.to(device), y.to(device)
                logits = model(x)
                val_ok += (logits.argmax(dim=1) == y).sum().item()
                val_n += len(y)
        val_acc = val_ok / max(1, val_n)
        print(f"Epoch {ep}/{epochs} | train_loss={tr_loss/tr_n:.4f} train_acc={tr_ok/tr_n:.4f} | val_acc={val_acc:.4f} ({time.time()-t0:.1f}s)")
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save({"state_dict": model.state_dict()}, best_path)

    ckpt = torch.load(best_path, map_location=device, weights_only=True)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    preds, targets = [], []
    with torch.inference_mode():
        for x, y in test_loader:
            logits = model(x.to(device))
            preds.extend(logits.argmax(dim=1).cpu().tolist())
            targets.extend(y.tolist())

    test_acc = float(accuracy_score(targets, preds))
    macro_f1 = float(f1_score(targets, preds, average="macro"))
    print(f"[LeafVision] Test Accuracy: {test_acc:.4f} | Macro F1: {macro_f1:.4f}")

    # Export to ONNX
    model_cpu = model.cpu().eval()
    onnx_path = OUT_DIR / "model.onnx"
    dummy = torch.randn(1, 3, IMG_SIZE, IMG_SIZE)
    torch.onnx.export(
        model_cpu,
        (dummy,),
        str(onnx_path),
        input_names=["image"],
        output_names=["logits"],
        opset_version=18,
        dynamo=True,
        external_data=False,
        dynamic_shapes=({0: torch.export.Dim("batch")},),
        verbose=False,
    )
    onnx.checker.check_model(str(onnx_path))

    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    x_test = torch.randn(2, 3, IMG_SIZE, IMG_SIZE, generator=torch.Generator().manual_seed(0))
    with torch.inference_mode():
        pt_out = model_cpu(x_test).numpy()
    ort_out = sess.run(None, {"image": x_test.numpy()})[0]
    max_diff = float(np.abs(pt_out - ort_out).max())
    assert max_diff < 1e-2, f"ONNX parity diff too high: {max_diff}"

    meta = {
        "task": "leaf",
        "arch": "mobilenet_v3_large",
        "dataset": "BrandonFors/Plant-Diseases-PlantVillage-Dataset",
        "classes": PLANTVILLAGE_CLASSES,
        "preprocess": {"image_size": IMG_SIZE, "mean": MEAN, "std": STD},
        "metrics": {
            "val_accuracy": round(best_val_acc, 4),
            "test_accuracy": round(test_acc, 4),
            "test_macro_f1": round(macro_f1, 4),
            "test_samples": len(targets),
            "onnx_parity_max_diff": round(max_diff, 6),
        },
        "onnx_size_mb": round(onnx_path.stat().st_size / 1e6, 2),
    }
    (OUT_DIR / "model.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (OUT_DIR / "evaluation.json").write_text(json.dumps(meta["metrics"], indent=2), encoding="utf-8")
    print(f"[LeafVision] Exported ONNX ({meta['onnx_size_mb']} MB) to {onnx_path}")
    return meta


if __name__ == "__main__":
    train_and_export()
