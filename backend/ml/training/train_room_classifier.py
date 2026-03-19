"""
Train Room-Type Classifier — MobileNetV3-Small fine-tuned on House_Room_Dataset.

Usage:
    cd /Users/msk/roomix/backend
    python -m ml.training.train_room_classifier [--epochs 20] [--lr 0.001]
"""
import argparse
import json
import time

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import models

from ml.configs.config import (
    HOUSE_ROOM_DIR, ROOM_CLASSES, ROOM_BATCH_SIZE,
    ROOM_EPOCHS, ROOM_LR, ROOM_CLASSIFIER_DIR,
)
from ml.datasets.image_datasets import (
    ManifestImageDataset, room_train_transforms, room_eval_transforms,
)
from ml.preprocessing.prepare_room_data import build_manifest
from ml.utils.common import set_seed, get_device, save_json, load_json


def build_model(num_classes: int) -> nn.Module:
    model = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT)
    # Freeze early layers for faster fine-tuning
    for param in model.features[:8].parameters():
        param.requires_grad = False
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)
    return model


def train_one_epoch(model, loader, criterion, optimizer, device):
    model.train()
    total_loss, correct, total = 0.0, 0, 0
    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)
        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * images.size(0)
        correct += (outputs.argmax(1) == labels).sum().item()
        total += labels.size(0)
    return total_loss / total, correct / total


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    correct, total = 0, 0
    all_preds, all_labels = [], []
    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)
        outputs = model(images)
        preds = outputs.argmax(1)
        correct += (preds == labels).sum().item()
        total += labels.size(0)
        all_preds.extend(preds.cpu().tolist())
        all_labels.extend(labels.cpu().tolist())
    return correct / total, all_preds, all_labels


def main(args):
    set_seed(42)
    device = get_device()
    print(f"Device: {device}")

    # Prepare data manifest
    manifest_path = ROOM_CLASSIFIER_DIR / "split_manifest.json"
    if manifest_path.exists() and not args.rebuild_manifest:
        manifest = load_json(manifest_path)
        print(f"Loaded existing manifest: {manifest['total']} images")
    else:
        manifest = build_manifest()

    # Build data loaders
    train_ds = ManifestImageDataset(manifest["splits"]["train"], HOUSE_ROOM_DIR, room_train_transforms())
    val_ds = ManifestImageDataset(manifest["splits"]["val"], HOUSE_ROOM_DIR, room_eval_transforms())

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=2, pin_memory=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=2, pin_memory=True)

    print(f"Train: {len(train_ds)}, Val: {len(val_ds)}")

    # Build model
    model = build_model(len(ROOM_CLASSES)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)

    best_val_acc = 0.0
    history = []
    weights_path = ROOM_CLASSIFIER_DIR / "best_weights.pth"
    start_time = time.time()

    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer, device)
        val_acc, _, _ = evaluate(model, val_loader, device)
        scheduler.step()

        record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 4),
            "val_acc": round(val_acc, 4),
            "lr": round(optimizer.param_groups[0]["lr"], 6),
        }
        history.append(record)
        print(f"  Epoch {epoch:02d}/{args.epochs}  loss={train_loss:.4f}  train_acc={train_acc:.3f}  val_acc={val_acc:.3f}")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), weights_path)
            print(f"    ✓ New best: {best_val_acc:.3f}")

    elapsed = time.time() - start_time

    # Save training metadata
    save_json({
        "model": "mobilenet_v3_small",
        "classes": ROOM_CLASSES,
        "num_classes": len(ROOM_CLASSES),
        "best_val_acc": round(best_val_acc, 4),
        "epochs_trained": args.epochs,
        "total_train_images": len(train_ds),
        "total_val_images": len(val_ds),
        "training_time_sec": round(elapsed, 1),
        "history": history,
    }, ROOM_CLASSIFIER_DIR / "training_meta.json")

    # Save label map
    save_json(
        {str(i): c for i, c in enumerate(ROOM_CLASSES)},
        ROOM_CLASSIFIER_DIR / "label_map.json",
    )

    print(f"\n✓ Room classifier training complete.")
    print(f"  Best val accuracy: {best_val_acc:.3f}")
    print(f"  Weights: {weights_path}")
    print(f"  Time: {elapsed:.0f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=ROOM_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=ROOM_BATCH_SIZE)
    parser.add_argument("--lr", type=float, default=ROOM_LR)
    parser.add_argument("--rebuild-manifest", action="store_true")
    main(parser.parse_args())
