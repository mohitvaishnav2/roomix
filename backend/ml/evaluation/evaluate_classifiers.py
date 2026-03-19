"""
Evaluate trained classifiers on held-out test splits.

Produces:
- Per-class precision / recall / F1
- Confusion matrix data
- Overall accuracy
- Saves results to artifact directories

Usage:
    cd /Users/msk/roomix/backend
    python -m ml.evaluation.evaluate_classifiers
"""
import json
from collections import Counter

import torch
from torch.utils.data import DataLoader

from ml.configs.config import (
    HOUSE_ROOM_DIR, PINTEREST_DIR,
    ROOM_CLASSES, STYLE_CLASSES_PINTEREST,
    ROOM_CLASSIFIER_DIR, STYLE_CLASSIFIER_DIR, ROOM_BATCH_SIZE,
    RECOMMENDATION_DIR,
)
from ml.datasets.image_datasets import (
    ManifestImageDataset, room_eval_transforms, style_eval_transforms,
)
from ml.inference.room_analyzer import _load_classifier
from ml.utils.common import get_device, load_json, save_json


def _compute_metrics(preds: list[int], labels: list[int], class_names: list[str]) -> dict:
    """Compute per-class precision, recall, F1 and overall accuracy."""
    n = len(class_names)
    tp = [0] * n
    fp = [0] * n
    fn = [0] * n

    for p, l in zip(preds, labels):
        if p == l:
            tp[p] += 1
        else:
            fp[p] += 1
            fn[l] += 1

    per_class = {}
    for i, name in enumerate(class_names):
        prec = tp[i] / (tp[i] + fp[i]) if (tp[i] + fp[i]) > 0 else 0
        rec = tp[i] / (tp[i] + fn[i]) if (tp[i] + fn[i]) > 0 else 0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0
        per_class[name] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": tp[i] + fn[i],
        }

    accuracy = sum(tp) / len(labels) if labels else 0
    macro_f1 = sum(v["f1"] for v in per_class.values()) / n if n else 0

    # Confusion matrix
    cm = [[0] * n for _ in range(n)]
    for p, l in zip(preds, labels):
        cm[l][p] += 1

    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": cm,
        "class_names": class_names,
        "total_samples": len(labels),
    }


@torch.no_grad()
def _run_eval(model, loader, device) -> tuple[list[int], list[int]]:
    model.eval()
    all_preds, all_labels = [], []
    for images, labels in loader:
        images = images.to(device)
        outputs = model(images)
        all_preds.extend(outputs.argmax(1).cpu().tolist())
        all_labels.extend(labels.tolist())
    return all_preds, all_labels


def evaluate_room_classifier():
    print("\n─── Room Classifier Evaluation ───")
    manifest_path = ROOM_CLASSIFIER_DIR / "split_manifest.json"
    if not manifest_path.exists():
        print("  ✗ No manifest found. Run preprocessing first.")
        return None

    manifest = load_json(manifest_path)
    test_samples = manifest["splits"]["test"]
    if not test_samples:
        print("  ✗ No test samples in manifest.")
        return None

    model = _load_classifier(ROOM_CLASSIFIER_DIR, len(ROOM_CLASSES))
    if model is None:
        print("  ✗ No trained weights found. Run training first.")
        return None

    device = get_device()
    model = model.to(device)

    test_ds = ManifestImageDataset(test_samples, HOUSE_ROOM_DIR, room_eval_transforms())
    test_loader = DataLoader(test_ds, batch_size=ROOM_BATCH_SIZE, shuffle=False, num_workers=2)

    print(f"  Test set: {len(test_ds)} images")
    preds, labels = _run_eval(model, test_loader, device)
    metrics = _compute_metrics(preds, labels, ROOM_CLASSES)

    save_json(metrics, ROOM_CLASSIFIER_DIR / "eval_metrics.json")
    print(f"  Accuracy: {metrics['accuracy']:.3f}")
    print(f"  Macro F1: {metrics['macro_f1']:.3f}")
    for name, vals in metrics["per_class"].items():
        print(f"    {name:12s}  P={vals['precision']:.3f}  R={vals['recall']:.3f}  F1={vals['f1']:.3f}  n={vals['support']}")
    return metrics


def evaluate_style_classifier():
    print("\n─── Style Classifier Evaluation ───")
    manifest_path = STYLE_CLASSIFIER_DIR / "split_manifest.json"
    if not manifest_path.exists():
        print("  ✗ No manifest found. Run preprocessing first.")
        return None

    manifest = load_json(manifest_path)
    test_samples = manifest["splits"]["test"]
    if not test_samples:
        print("  ✗ No test samples.")
        return None

    model = _load_classifier(STYLE_CLASSIFIER_DIR, len(STYLE_CLASSES_PINTEREST))
    if model is None:
        print("  ✗ No trained weights found. Run training first.")
        return None

    device = get_device()
    model = model.to(device)

    test_ds = ManifestImageDataset(test_samples, PINTEREST_DIR, style_eval_transforms())
    test_loader = DataLoader(test_ds, batch_size=ROOM_BATCH_SIZE, shuffle=False, num_workers=2)

    print(f"  Test set: {len(test_ds)} images")
    preds, labels = _run_eval(model, test_loader, device)
    metrics = _compute_metrics(preds, labels, STYLE_CLASSES_PINTEREST)

    save_json(metrics, STYLE_CLASSIFIER_DIR / "eval_metrics.json")
    print(f"  Accuracy: {metrics['accuracy']:.3f}")
    print(f"  Macro F1: {metrics['macro_f1']:.3f}")
    for name, vals in metrics["per_class"].items():
        print(f"    {name:12s}  P={vals['precision']:.3f}  R={vals['recall']:.3f}  F1={vals['f1']:.3f}  n={vals['support']}")
    return metrics


def evaluate_recommendation_engine():
    """Qualitative evaluation checklist for the recommendation engine."""
    print("\n─── Recommendation Engine Evaluation (Qualitative) ───")
    from ml.inference.recommendation_engine import get_engine
    engine = get_engine()

    test_cases = [
        {"room_type": "LivingRoom", "style": "modern", "culture": "Japanese", "theme": "Minimal"},
        {"room_type": "Bedroom", "style": "boho", "culture": "Indian Traditional", "theme": "Royal"},
        {"room_type": "Kitchen", "style": "scandinavian", "culture": "Scandinavian", "theme": "Gen Z"},
    ]

    results = []
    for tc in test_cases:
        room_info = {
            "room_type": tc["room_type"],
            "style": tc["style"],
            "furniture": ["Sofa", "Table"],
            "lighting": "Moderate",
            "dominant_colors": ["#FFFFFF", "#333333"],
        }
        recs = engine.generate(room_info, tc["culture"], tc["theme"])
        # Check completeness
        checks = {
            "has_furniture": len(recs.get("furniture", [])) >= 2,
            "has_colors": len(recs.get("colors", [])) >= 3,
            "has_lighting": len(recs.get("lighting", [])) >= 1,
            "has_layout": len(recs.get("layout", [])) >= 1,
            "culture_relevant": any(tc["culture"].lower().split()[0] in str(recs).lower()
                                    for _ in [1]),
        }
        passed = sum(checks.values())
        total = len(checks)
        print(f"  {tc['culture']} + {tc['theme']} ({tc['room_type']}): {passed}/{total} checks passed")
        results.append({"test_case": tc, "checks": checks, "passed": passed, "total": total})

    save_json(results, RECOMMENDATION_DIR / "eval_qualitative.json")
    return results


def main():
    room_metrics = evaluate_room_classifier()
    style_metrics = evaluate_style_classifier()
    rec_results = evaluate_recommendation_engine()

    print("\n─── Evaluation Summary ───")
    if room_metrics:
        print(f"  Room Classifier:  accuracy={room_metrics['accuracy']:.3f}, macro_F1={room_metrics['macro_f1']:.3f}")
    else:
        print("  Room Classifier:  NOT EVALUATED (no weights or manifest)")
    if style_metrics:
        print(f"  Style Classifier: accuracy={style_metrics['accuracy']:.3f}, macro_F1={style_metrics['macro_f1']:.3f}")
    else:
        print("  Style Classifier: NOT EVALUATED (no weights or manifest)")
    if rec_results:
        total_passed = sum(r["passed"] for r in rec_results)
        total_checks = sum(r["total"] for r in rec_results)
        print(f"  Recommendation:   {total_passed}/{total_checks} qualitative checks passed")


if __name__ == "__main__":
    main()
