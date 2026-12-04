"""
Downloads and prepares clean, multi-source Computer Vision datasets from HuggingFace:
1. Multi-Dataset Fruit Ripeness (replaces `leftin` Kaggle screenshot-leakage dataset):
   - Carlosmg23/fruit-ripeness-12clases (Apple, Banana, Mango: *_unripe vs *_ripe crops)
   - darthraider/fruit-ripeness-detection-dataset (Raw vs Ripe Banana & Mango images)
   -> Organizes into cv/fruit-vision/data/raw/ripeness/{unripe,ripe}/<group>/ with short safe paths.
2. Crop Leaf Disease & Health (matching FieldVisionPage + Hardware Report Track B):
   - BrandonFors/Plant-Diseases-PlantVillage-Dataset (54,305 images across 38 leaf classes)
   -> Saves into cv/data/plantvillage_parquet/ for fast PyTorch Dataset loading.
"""

import hashlib
import io
import re
import shutil
import zipfile
from pathlib import Path

import pandas as pd
import requests
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[2]
CV_DIR = ROOT_DIR / "cv"
FV_DATA_DIR = CV_DIR / "fruit-vision" / "data" / "raw" / "ripeness"
PV_DATA_DIR = CV_DIR / "data" / "plantvillage_parquet"
CACHE_DIR = CV_DIR / "data" / "_downloads"


def _download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 100_000:
        print(f"Using cached {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)", flush=True)
        return dest
    print(f"Downloading {url} -> {dest}...", flush=True)
    with requests.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    print(f"Saved {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)", flush=True)
    return dest


def prepare_multi_ripeness() -> int:
    # Clean any partial prior directory so no mislabeled or stale files remain
    if FV_DATA_DIR.exists():
        shutil.rmtree(FV_DATA_DIR)
    FV_DATA_DIR.mkdir(parents=True, exist_ok=True)
    total = 0

    # Source 1: Carlosmg23/fruit-ripeness-12clases (Apple, Banana, Mango)
    zip_path = _download_file(
        "https://huggingface.co/datasets/Carlosmg23/fruit-ripeness-12clases/resolve/main/fruit-ripeness-12clases.zip",
        CACHE_DIR / "fruit-ripeness-12clases.zip",
    )
    print("Extracting Carlosmg23/fruit-ripeness-12clases (*_unripe vs *_ripe)...", flush=True)
    with zipfile.ZipFile(zip_path) as zf:
        for idx, info in enumerate(zf.infolist()):
            if info.is_dir() or not info.filename.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            parts = info.filename.replace("\\", "/").split("/")
            cls_dir = parts[-2].lower() if len(parts) >= 2 else ""
            if cls_dir.endswith("_unripe"):
                label = "unripe"
            elif cls_dir.endswith("_ripe"):
                label = "ripe"
            else:
                continue  # skip overripe & rotten for crisp binary ripeness boundary

            stem = Path(info.filename).stem
            m = re.match(r"(.+?)_(?:jpg|png|jpeg|rf)", stem, re.I)
            raw_grp = m.group(1) if m else stem
            short_hash = hashlib.md5(raw_grp.encode("utf-8")).hexdigest()[:10]
            grp = f"cmg_{cls_dir.split('_')[0]}_{short_hash}"

            out_dir = FV_DATA_DIR / label / grp
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"c_{idx:05d}.jpg"
            with zf.open(info) as src_f:
                Image.open(src_f).convert("RGB").save(out_file, format="JPEG", quality=92)
            total += 1

    # Source 2: darthraider/fruit-ripeness-detection-dataset (Raw vs Ripe Banana & Mango)
    label_map = {0: "unripe", 1: "unripe", 2: "ripe", 3: "ripe"}
    for split, fname in [
        ("train", "data/train-00000-of-00001.parquet"),
        ("test", "data/test-00000-of-00001.parquet"),
    ]:
        pq_path = _download_file(
            f"https://huggingface.co/datasets/darthraider/fruit-ripeness-detection-dataset/resolve/main/{fname}",
            CACHE_DIR / f"darthraider_{split}.parquet",
        )
        df = pd.read_parquet(pq_path)
        print(f"Extracting darthraider {split}: {len(df)} rows...", flush=True)
        for idx, row in df.iterrows():
            lbl = label_map.get(int(row["label"]))
            if not lbl:
                continue
            grp = f"dr_{split}_{int(row['label'])}_{idx // 15:04d}"
            out_dir = FV_DATA_DIR / lbl / grp
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"d_{split}_{idx:05d}.jpg"
            img_data = row["image"]
            raw_bytes = img_data["bytes"] if isinstance(img_data, dict) else img_data
            Image.open(io.BytesIO(raw_bytes)).convert("RGB").save(out_file, format="JPEG", quality=90)
            total += 1

    unripe_cnt = sum(1 for _ in (FV_DATA_DIR / "unripe").rglob("*.jpg"))
    ripe_cnt = sum(1 for _ in (FV_DATA_DIR / "ripe").rglob("*.jpg"))
    print(f"Prepared total {total} multi-dataset fruit images -> unripe={unripe_cnt}, ripe={ripe_cnt}", flush=True)
    return total


def download_plantvillage_parquets() -> None:
    PV_DATA_DIR.mkdir(parents=True, exist_ok=True)
    files = [
        ("train-00000-of-00002.parquet", "https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset/resolve/main/data/train-00000-of-00002.parquet"),
        ("train-00001-of-00002.parquet", "https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset/resolve/main/data/train-00001-of-00002.parquet"),
        ("test-00000-of-00001.parquet", "https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset/resolve/main/data/test-00000-of-00001.parquet"),
    ]
    for name, url in files:
        _download_file(url, PV_DATA_DIR / name)


if __name__ == "__main__":
    prepare_multi_ripeness()
    download_plantvillage_parquets()
