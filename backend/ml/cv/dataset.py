"""Sea-state image dataset loading.

Points at the real MU-SSiD dataset structure once downloaded:
    datasets/raw/images/224x224/224x224/{1. Training,2. Validation,3. Testing}/{1,2,3,4}/

Class folders 1-4 are Beaufort wind-force-scale sea states.
"""

from __future__ import annotations

from pathlib import Path

import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

CLASS_NAMES = ["beaufort_1", "beaufort_2", "beaufort_3", "beaufort_4"]
IMAGE_SIZE = 224

_NORMALIZE_MEAN = [0.485, 0.456, 0.406]
_NORMALIZE_STD = [0.229, 0.224, 0.225]


_TRAIN_TRANSFORM = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(_NORMALIZE_MEAN, _NORMALIZE_STD),
    ]
)


_EVAL_TRANSFORM = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(_NORMALIZE_MEAN, _NORMALIZE_STD),
    ]
)


DataLoaderType = DataLoader[tuple[torch.Tensor, int]]


def build_dataloaders(
    split_dirs: tuple[Path, Path, Path],
    batch_size: int = 32,
    num_workers: int = 0,
) -> tuple[DataLoaderType, DataLoaderType, DataLoaderType, list[str]]:
    """Build train/val/test DataLoaders from an ImageFolder-compatible directory tree."""

    train_dir, val_dir, test_dir = split_dirs

    train_ds = datasets.ImageFolder(
        str(train_dir),
        transform=_TRAIN_TRANSFORM,
    )

    val_ds = datasets.ImageFolder(
        str(val_dir),
        transform=_EVAL_TRANSFORM,
    )

    test_ds = datasets.ImageFolder(
        str(test_dir),
        transform=_EVAL_TRANSFORM,
    )

    class_names = [
        f"beaufort_{c}"
        for c in sorted(
            train_ds.classes,
            key=lambda x: int(x),
        )
    ]

    train_loader = DataLoader(
        train_ds,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
    )

    val_loader = DataLoader(
        val_ds,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
    )

    test_loader = DataLoader(
        test_ds,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
    )

    return train_loader, val_loader, test_loader, class_names


def denormalize(tensor: torch.Tensor) -> torch.Tensor:
    """Invert the ImageNet normalization for visualization."""

    mean = torch.tensor(_NORMALIZE_MEAN).view(3, 1, 1)
    std = torch.tensor(_NORMALIZE_STD).view(3, 1, 1)

    return (tensor * std + mean).clamp(0, 1)