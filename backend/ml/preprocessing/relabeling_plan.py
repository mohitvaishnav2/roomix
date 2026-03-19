"""
Relabeling Plan — schema templates and analysis for mapping current dataset
labels to the RoomIX culture and theme taxonomy.

Produces CSV templates for manual annotation.

Usage:
    cd /Users/msk/roomix/backend
    python -m ml.preprocessing.relabeling_plan
"""
import csv
from pathlib import Path

from ml.configs.config import (
    PINTEREST_DIR, STYLE_CLASSES_PINTEREST,
    ROOMIX_CULTURES, ROOMIX_THEMES,
    STYLE_TO_CULTURE_MAP, STYLE_TO_THEME_MAP,
    ML_ROOT,
)

RELABEL_DIR = ML_ROOT / "preprocessing" / "relabel_templates"


def generate_culture_relabel_csv():
    """
    Create a CSV template for manually relabeling Pinterest images
    with RoomIX culture labels.
    """
    RELABEL_DIR.mkdir(parents=True, exist_ok=True)
    out = RELABEL_DIR / "culture_relabel_template.csv"

    fieldnames = [
        "image_path", "original_style", "room_type",
        "mapped_culture", "mapping_confidence", "reviewer", "notes",
    ]

    IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
    rows = []
    for room_dir in sorted(PINTEREST_DIR.iterdir()):
        if not room_dir.is_dir():
            continue
        for style_dir in sorted(room_dir.iterdir()):
            if not style_dir.is_dir():
                continue
            style = style_dir.name.lower()
            mapped = STYLE_TO_CULTURE_MAP.get(style, "NEEDS_MANUAL_REVIEW")
            confidence = "auto" if mapped != "NEEDS_MANUAL_REVIEW" else "none"
            for img in sorted(style_dir.iterdir()):
                if img.suffix.lower() in IMAGE_EXTS:
                    rows.append({
                        "image_path": str(img.relative_to(PINTEREST_DIR)),
                        "original_style": style,
                        "room_type": room_dir.name,
                        "mapped_culture": mapped,
                        "mapping_confidence": confidence,
                        "reviewer": "",
                        "notes": "",
                    })

    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✓ Culture relabel template: {len(rows)} rows → {out}")
    return rows


def generate_theme_relabel_csv():
    """Create a CSV template for theme relabeling."""
    RELABEL_DIR.mkdir(parents=True, exist_ok=True)
    out = RELABEL_DIR / "theme_relabel_template.csv"

    fieldnames = [
        "image_path", "original_style", "room_type",
        "mapped_theme", "mapping_confidence", "reviewer", "notes",
    ]

    IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
    rows = []
    for room_dir in sorted(PINTEREST_DIR.iterdir()):
        if not room_dir.is_dir():
            continue
        for style_dir in sorted(room_dir.iterdir()):
            if not style_dir.is_dir():
                continue
            style = style_dir.name.lower()
            mapped = STYLE_TO_THEME_MAP.get(style, "NEEDS_MANUAL_REVIEW")
            confidence = "auto" if mapped != "NEEDS_MANUAL_REVIEW" else "none"
            for img in sorted(style_dir.iterdir()):
                if img.suffix.lower() in IMAGE_EXTS:
                    rows.append({
                        "image_path": str(img.relative_to(PINTEREST_DIR)),
                        "original_style": style,
                        "room_type": room_dir.name,
                        "mapped_theme": mapped,
                        "mapping_confidence": confidence,
                        "reviewer": "",
                        "notes": "",
                    })

    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✓ Theme relabel template: {len(rows)} rows → {out}")
    return rows


def print_mapping_analysis():
    """Print honest assessment of label mapping coverage."""
    print("\n═══ RELABELING ANALYSIS ═══")
    print("\n── Culture Mapping Coverage ──")
    for culture in ROOMIX_CULTURES:
        sources = [s for s, c in STYLE_TO_CULTURE_MAP.items() if c == culture]
        if sources:
            print(f"  ✓ {culture:25s} ← {', '.join(sources)} (auto-mappable, but weak proxy)")
        else:
            print(f"  ✗ {culture:25s} ← NO MAPPING — requires manual labeling from scratch")

    print("\n── Theme Mapping Coverage ──")
    for theme in ROOMIX_THEMES:
        sources = [s for s, t in STYLE_TO_THEME_MAP.items() if t == theme]
        if sources:
            print(f"  ✓ {theme:15s} ← {', '.join(sources)} (auto-mappable, approximate)")
        else:
            print(f"  ✗ {theme:15s} ← NO MAPPING — requires manual labeling")

    print("\n── Minimum Images Needed per Class (for prototype) ──")
    print("  Target: 200 images per culture, 300 per theme for fine-tuning")
    print("  Currently: 0 images with verified RoomIX culture/theme labels")

    print("\n── Priority Relabeling Order ──")
    print("  1. scandinavian images (706 images) → Scandinavian culture + Minimal theme")
    print("  2. minimalist images (744 images) → Minimal theme + partial Western Modern")
    print("  3. modern images (1028 images) → Western Modern culture + Gen Z theme")
    print("  4. industrial images (859 images) → Western Modern culture (weak)")
    print("  5. boho images (918 images) → NEEDS REVIEW: potentially African or Indian Traditional")
    print("  6. Parquet Japanese images (103) → Japanese culture (small but direct)")
    print("  7. Parquet Nordic images (215) → Scandinavian culture (good supplement)")
    print("  8. test_labels.csv mediterranean (198) → Mediterranean culture (no images in repo though)")

    print("\n── Cultures with ZERO usable data ──")
    print("  • Indian Traditional — no images or labels in any dataset")
    print("  • Arabic — no images or labels in any dataset")
    print("  • African — no images or labels in any dataset")
    print("  These require either web-scraping + manual verification or manual collection.")


if __name__ == "__main__":
    print_mapping_analysis()
    print()
    generate_culture_relabel_csv()
    generate_theme_relabel_csv()
