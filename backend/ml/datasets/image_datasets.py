"""
PyTorch dataset loaders for room and style classifiers.
"""
from pathlib import Path

from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms

from ml.configs.config import ROOM_IMG_SIZE, STYLE_IMG_SIZE


def room_train_transforms():
    return transforms.Compose([
        transforms.RandomResizedCrop(ROOM_IMG_SIZE, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.15, hue=0.05),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


def room_eval_transforms():
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(ROOM_IMG_SIZE),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


def style_train_transforms():
    return transforms.Compose([
        transforms.RandomResizedCrop(STYLE_IMG_SIZE, scale=(0.75, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(10),
        transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


def style_eval_transforms():
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(STYLE_IMG_SIZE),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


class ManifestImageDataset(Dataset):
    """
    Loads images from a split manifest produced by preprocessing.
    Each entry has: {"path": relative_str, "label": str, "label_idx": int}
    """

    def __init__(self, samples: list[dict], base_dir: Path, transform=None):
        self.samples = samples
        self.base_dir = base_dir
        self.transform = transform

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        entry = self.samples[idx]
        img_path = self.base_dir / entry["path"]
        image = Image.open(img_path).convert("RGB")
        if self.transform:
            image = self.transform(image)
        return image, entry["label_idx"]
