"""
RoomIX ML — Central configuration for all training and inference.
"""
import os
from pathlib import Path

# ─── Paths ──────────────────────────────────────────────────────────
BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent  # .../backend/
ML_ROOT = BACKEND_ROOT / "ml"
DATASET_ROOT = BACKEND_ROOT / "dataset"
ARTIFACTS_ROOT = ML_ROOT / "artifacts"

# Dataset paths
HOUSE_ROOM_DIR = DATASET_ROOT / "House_Room_Dataset"
PINTEREST_DIR = DATASET_ROOT / "Pinterest Interior Design Images and Metadata"
INTERIOR_DESIGN_CSV = DATASET_ROOT / "archive (2)" / "interior_design_dataset.csv"
ECOMMERCE_FURNITURE_CSV = DATASET_ROOT / "ecommerce_furniture_dataset_2024.csv"
BAR_CSV = DATASET_ROOT / "bar.csv"
CONVERSATION_CSV = DATASET_ROOT / "Conversation.csv"
PARQUET_FILE = DATASET_ROOT / "train-00000-of-00001.parquet"
TEST_LABELS_CSV = DATASET_ROOT / "test_labels.csv"

# Artifact paths
ROOM_CLASSIFIER_DIR = ARTIFACTS_ROOT / "room_classifier"
STYLE_CLASSIFIER_DIR = ARTIFACTS_ROOT / "style_classifier"
RECOMMENDATION_DIR = ARTIFACTS_ROOT / "recommendation"
CHATBOT_DIR = ARTIFACTS_ROOT / "chatbot"

# ─── Room Classifier ───────────────────────────────────────────────
ROOM_CLASSES = ["Bathroom", "Bedroom", "Dining", "Kitchen", "LivingRoom"]
ROOM_LABEL_FIX = {
    "Dinning": "Dining",
    "Livingroom": "LivingRoom",
    "Living Room": "LivingRoom",
}
ROOM_IMG_SIZE = 224
ROOM_BATCH_SIZE = 32
ROOM_EPOCHS = 20
ROOM_LR = 1e-3
ROOM_TRAIN_SPLIT = 0.7
ROOM_VAL_SPLIT = 0.15
ROOM_TEST_SPLIT = 0.15

# ─── Style Classifier ──────────────────────────────────────────────
# Direct labels from Pinterest dataset
STYLE_CLASSES_PINTEREST = ["boho", "industrial", "minimalist", "modern", "scandinavian"]
# Extended labels from test_labels.csv / parquet (available but need separate images)
STYLE_CLASSES_EXTENDED = [
    "asian", "coastal", "contemporary", "craftsman", "eclectic",
    "farmhouse", "french-country", "industrial", "mediterranean",
    "mid-century-modern", "modern", "rustic", "scandinavian",
    "shabby-chic-style", "southwestern", "traditional", "transitional",
    "tropical", "victorian",
]
# Parquet style labels (image+text pairs)
PARQUET_STYLE_LABELS = ["Modern", "Nordic", "Japanese", "Industrial", "Luxury", "Country"]
STYLE_IMG_SIZE = 224
STYLE_BATCH_SIZE = 32
STYLE_EPOCHS = 20
STYLE_LR = 1e-3

# ─── RoomIX Target Labels ──────────────────────────────────────────
ROOMIX_CULTURES = [
    "Indian Traditional", "Japanese", "Arabic", "Mediterranean",
    "Scandinavian", "African", "Western Modern",
]
ROOMIX_THEMES = ["Gen Z", "Royal", "Classic", "Minimal"]

# ─── Style → RoomIX Culture Mapping (partial, honest) ──────────────
# Only styles with a defensible mapping are listed.
# Everything else requires manual relabeling.
STYLE_TO_CULTURE_MAP = {
    "scandinavian": "Scandinavian",
    "mediterranean": "Mediterranean",
    "asian": "Japanese",           # weak proxy — not exact
    "japanese": "Japanese",        # parquet label
    "modern": "Western Modern",    # weak proxy
    "contemporary": "Western Modern",
    "industrial": "Western Modern",  # weak proxy
    "mid-century-modern": "Western Modern",
    # NO mapping for: Indian Traditional, Arabic, African
}

STYLE_TO_THEME_MAP = {
    "minimalist": "Minimal",
    "modern": "Gen Z",            # weak proxy
    "traditional": "Classic",
    "victorian": "Royal",         # weak proxy
    "french-country": "Classic",
    "luxury": "Royal",            # parquet label
    "shabby-chic-style": "Classic",
    # Gen Z, Royal largely unmapped
}

# ─── Inference ──────────────────────────────────────────────────────
DEVICE = "mps"  # macOS Apple Silicon; fallback to "cpu"
INFERENCE_BATCH_SIZE = 1
DOMINANT_COLORS_K = 5
