"""
Prepare Pinterest Interior Design dataset for style classifier training.

Reads the existing train/val/test CSV splits, resolves image paths to
the actual local directories, and produces a unified manifest.

Output: ml/artifacts/style_classifier/split_manifest.json
"""
import csv
import random
from pathlib import Path
from collections import Counter

from ml.configs.config import (
    PINTEREST_DIR, STYLE_CLASSES_PINTEREST, STYLE_CLASSIFIER_DIR,
)
from ml.utils.common import set_seed, save_json

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _resolve_csv_path(raw_path: str) -> Path | None:
    """
    CSV paths look like: ../data/raw/kitchen/modern/kitchen_modern_224.jpg
    Map to local: PINTEREST_DIR/kitchen/modern/kitchen_modern_224.jpg
    """
    parts = raw_path.replace("\\", "/").split("/")
    # Find the room/style/filename tail
    if len(parts) >= 3:
        local = PINTEREST_DIR / parts[-3] / parts[-2] / parts[-1]
    else:
        local = PINTEREST_DIR / "/".join(parts)
    return local if local.exists() else None


def _load_split_csv(csv_name: str) -> list[dict]:
    csv_path = PINTEREST_DIR / csv_name
    if not csv_path.exists():
        return []
    samples = []
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            style = row["style"].strip().lower()
            if style not in STYLE_CLASSES_PINTEREST:
                continue
            resolved = _resolve_csv_path(row["image_path"])
            if resolved is None:
                continue
            samples.append({
                "path": str(resolved.relative_to(PINTEREST_DIR)),
                "label": style,
                "label_idx": STYLE_CLASSES_PINTEREST.index(style),
            })
    return samples


def _walk_directories() -> list[dict]:
    """Fallback: walk room/style directory structure."""
    samples = []
    for room_dir in sorted(PINTEREST_DIR.iterdir()):
        if not room_dir.is_dir():
            continue
        for style_dir in sorted(room_dir.iterdir()):
            if not style_dir.is_dir():
                continue
            style = style_dir.name.lower()
            if style not in STYLE_CLASSES_PINTEREST:
                continue
            idx = STYLE_CLASSES_PINTEREST.index(style)
            for img in style_dir.iterdir():
                if img.suffix.lower() in IMAGE_EXTS:
                    samples.append({
                        "path": str(img.relative_to(PINTEREST_DIR)),
                        "label": style,
                        "label_idx": idx,
                    })
    return samples


def build_manifest() -> dict:
    set_seed(42)

    train = _load_split_csv("train_data.csv")
    val = _load_split_csv("val_data.csv")
    test = _load_split_csv("test_data.csv")

    # If CSV loading found few samples, fall back to directory walk
    csv_total = len(train) + len(val) + len(test)
    if csv_total < 100:
        print("  CSV paths did not resolve; falling back to directory walk")
        all_samples = _walk_directories()
        random.shuffle(all_samples)
        n = len(all_samples)
        n_train = int(n * 0.7)
        n_val = int(n * 0.15)
        train = all_samples[:n_train]
        val = all_samples[n_train:n_train + n_val]
        test = all_samples[n_train + n_val:]

    all_samples = train + val + test
    manifest = {
        "classes": STYLE_CLASSES_PINTEREST,
        "total": len(all_samples),
        "splits": {"train": train, "val": val, "test": test},
        "class_counts": dict(Counter(s["label"] for s in all_samples)),
    }

    out_path = STYLE_CLASSIFIER_DIR / "split_manifest.json"
    save_json(manifest, out_path)
    print(f"✓ Style manifest: {len(all_samples)} images, {len(STYLE_CLASSES_PINTEREST)} classes → {out_path}")
    for split, items in manifest["splits"].items():
        print(f"    {split}: {len(items)}")
    return manifest


if __name__ == "__main__":
    build_manifest()
