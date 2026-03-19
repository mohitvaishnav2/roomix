"""
Prepare House_Room_Dataset for training.

Reads the folder-per-class structure, normalises labels, and produces
a JSON manifest with train/val/test splits.

Output: ml/artifacts/room_classifier/split_manifest.json
"""
import json
import random
from pathlib import Path
from collections import Counter

from ml.configs.config import (
    HOUSE_ROOM_DIR, ROOM_CLASSES, ROOM_LABEL_FIX,
    ROOM_TRAIN_SPLIT, ROOM_VAL_SPLIT, ROOM_CLASSIFIER_DIR,
)
from ml.utils.common import set_seed, save_json

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def build_manifest() -> dict:
    """Scan House_Room_Dataset and produce a reproducible split manifest."""
    set_seed(42)
    samples = []

    for class_dir in sorted(HOUSE_ROOM_DIR.iterdir()):
        if not class_dir.is_dir():
            continue
        raw_label = class_dir.name
        label = ROOM_LABEL_FIX.get(raw_label, raw_label)
        if label not in ROOM_CLASSES:
            print(f"  ⚠ Skipping unknown class dir: {raw_label}")
            continue
        for img in class_dir.iterdir():
            if img.suffix.lower() in IMAGE_EXTS:
                samples.append({
                    "path": str(img.relative_to(HOUSE_ROOM_DIR)),
                    "label": label,
                    "label_idx": ROOM_CLASSES.index(label),
                })

    random.shuffle(samples)
    n = len(samples)
    n_train = int(n * ROOM_TRAIN_SPLIT)
    n_val = int(n * ROOM_VAL_SPLIT)

    manifest = {
        "classes": ROOM_CLASSES,
        "total": n,
        "splits": {
            "train": samples[:n_train],
            "val": samples[n_train:n_train + n_val],
            "test": samples[n_train + n_val:],
        },
        "class_counts": dict(Counter(s["label"] for s in samples)),
    }

    out_path = ROOM_CLASSIFIER_DIR / "split_manifest.json"
    save_json(manifest, out_path)
    print(f"✓ Room manifest: {n} images, {len(ROOM_CLASSES)} classes → {out_path}")
    for split, items in manifest["splits"].items():
        print(f"    {split}: {len(items)}")
    return manifest


if __name__ == "__main__":
    build_manifest()
