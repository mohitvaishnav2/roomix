"""
Room Analysis Pipeline — combines trained classifiers + heuristics into
a single structured output suitable for the /api/analyze-room endpoint.

Components:
1. Room type classifier  (trained, MobileNetV3)
2. Style classifier      (trained, MobileNetV3)
3. Dominant colour extraction (k-means, heuristic)
4. Furniture estimation  (heuristic per room type — honest, not detection)
5. Lighting estimation   (brightness heuristic)
6. Layout cues           (room-type template)
"""
import io
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms
from sklearn.cluster import KMeans

from ml.configs.config import (
    ROOM_CLASSES, STYLE_CLASSES_PINTEREST, ROOM_IMG_SIZE,
    ROOM_CLASSIFIER_DIR, STYLE_CLASSIFIER_DIR, DOMINANT_COLORS_K,
)
from ml.utils.common import get_device, load_json


def _load_classifier(artifact_dir: Path, num_classes: int) -> nn.Module | None:
    """Load a trained MobileNetV3-Small from artifact directory."""
    weights_path = artifact_dir / "best_weights.pth"
    if not weights_path.exists():
        return None
    model = models.mobilenet_v3_small(weights=None)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)
    model.load_state_dict(torch.load(weights_path, map_location="cpu", weights_only=True))
    model.eval()
    return model


_eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(ROOM_IMG_SIZE),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])


# Heuristic furniture per room type (honest: we are NOT detecting furniture,
# just suggesting plausible items based on the classified room type)
_ROOM_FURNITURE = {
    "Bathroom": ["Vanity", "Mirror", "Towel rack", "Shower/bathtub"],
    "Bedroom": ["Bed", "Nightstand", "Wardrobe", "Dresser"],
    "Dining": ["Dining table", "Chairs", "Sideboard", "Pendant light"],
    "Kitchen": ["Cabinets", "Counter", "Sink", "Refrigerator"],
    "LivingRoom": ["Sofa", "Coffee table", "TV stand", "Bookshelf"],
}

_ROOM_LAYOUT = {
    "Bathroom": "Compact wet-zone layout; fixtures along walls",
    "Bedroom": "Bed-centred layout with nightstands flanking",
    "Dining": "Central table arrangement with peripheral storage",
    "Kitchen": "Work-triangle layout (sink–stove–fridge)",
    "LivingRoom": "Conversation-area seating with focal wall",
}


def _extract_dominant_colors(image: Image.Image, k: int = DOMINANT_COLORS_K) -> list[str]:
    """Extract top-k dominant colours as hex strings via k-means."""
    img = image.resize((100, 100))
    pixels = np.array(img).reshape(-1, 3).astype(np.float64)
    km = KMeans(n_clusters=k, n_init=3, max_iter=100, random_state=42)
    km.fit(pixels)
    # Sort by cluster size descending
    counts = np.bincount(km.labels_, minlength=k)
    order = np.argsort(-counts)
    hexes = []
    for idx in order:
        r, g, b = km.cluster_centers_[idx].astype(int)
        hexes.append(f"#{r:02X}{g:02X}{b:02X}")
    return hexes


def _estimate_lighting(image: Image.Image) -> str:
    """Simple brightness-based lighting assessment."""
    gray = np.array(image.convert("L"))
    mean_brightness = gray.mean()
    if mean_brightness > 170:
        return "Bright, well-lit space with strong natural/artificial light"
    elif mean_brightness > 120:
        return "Moderately lit; balanced natural and ambient light"
    elif mean_brightness > 70:
        return "Subdued or warm lighting; may benefit from additional light sources"
    else:
        return "Dim or dark; limited light sources visible"


class RoomAnalyzer:
    """Full room analysis pipeline."""

    def __init__(self):
        self.device = get_device()
        self.room_model = _load_classifier(ROOM_CLASSIFIER_DIR, len(ROOM_CLASSES))
        self.style_model = _load_classifier(STYLE_CLASSIFIER_DIR, len(STYLE_CLASSES_PINTEREST))

        if self.room_model:
            self.room_model = self.room_model.to(self.device)
            print("✓ Room classifier loaded from trained weights")
        else:
            print("⚠ Room classifier weights not found — using pretrained backbone fallback")
            self.room_model = self._pretrained_fallback(len(ROOM_CLASSES))

        if self.style_model:
            self.style_model = self.style_model.to(self.device)
            print("✓ Style classifier loaded from trained weights")
        else:
            print("⚠ Style classifier weights not found — using pretrained backbone fallback")
            self.style_model = self._pretrained_fallback(len(STYLE_CLASSES_PINTEREST))

    def _pretrained_fallback(self, num_classes: int) -> nn.Module:
        """Return a pretrained MobileNetV3 with random final layer (for demo)."""
        model = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT)
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)
        model.eval()
        return model.to(self.device)

    @torch.no_grad()
    def analyze(self, image: Image.Image) -> dict:
        """Run full analysis pipeline on a PIL Image."""
        tensor = _eval_transform(image).unsqueeze(0).to(self.device)

        # Room type
        room_logits = self.room_model(tensor)
        room_probs = torch.softmax(room_logits, dim=1)[0]
        room_idx = room_probs.argmax().item()
        room_type = ROOM_CLASSES[room_idx]
        room_conf = room_probs[room_idx].item()

        # Style
        style_logits = self.style_model(tensor)
        style_probs = torch.softmax(style_logits, dim=1)[0]
        style_idx = style_probs.argmax().item()
        style = STYLE_CLASSES_PINTEREST[style_idx]
        style_conf = style_probs[style_idx].item()

        # Heuristics
        colors = _extract_dominant_colors(image)
        lighting = _estimate_lighting(image)
        furniture = _ROOM_FURNITURE.get(room_type, ["Unknown"])
        layout = _ROOM_LAYOUT.get(room_type, "Standard layout")

        w, h = image.size
        aspect = w / h if h > 0 else 1.0
        est_width = round(3.5 + aspect * 1.5, 1)
        est_length = round(est_width / aspect, 1) if aspect > 0 else est_width
        dimensions = f"Approximately {est_width}m × {est_length}m (estimated from aspect ratio)"

        return {
            "room_type": room_type,
            "room_confidence": round(room_conf, 3),
            "style": style,
            "style_confidence": round(style_conf, 3),
            "dimensions": dimensions,
            "furniture": furniture,
            "lighting": lighting,
            "dominant_colors": colors,
            "layout": layout,
        }


# Singleton
_instance: RoomAnalyzer | None = None


def get_analyzer() -> RoomAnalyzer:
    global _instance
    if _instance is None:
        _instance = RoomAnalyzer()
    return _instance
