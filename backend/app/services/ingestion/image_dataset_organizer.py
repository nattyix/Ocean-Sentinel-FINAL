"""Ocean/sea-state image dataset organizer.

Takes a flat directory of labeled source images and organizes them into
the train/validation/test split structure the CV pipeline (Sprint 3+)
expects, writing sidecar metadata rather than mutating image bytes.
Actual image acquisition (downloading satellite/sea-state imagery) is
out of scope for this module — it operates on whatever images already
exist under `source_dir`, per-label subfolder.
"""

from __future__ import annotations

import random
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.models.image import DatasetSplit, SeaStateLabel

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class SplitRatios:
    train: float = 0.7
    validation: float = 0.15
    test: float = 0.15

    def __post_init__(self) -> None:
        total = round(self.train + self.validation + self.test, 6)
        if total != 1.0:
            raise ValueError(f"Split ratios must sum to 1.0, got {total}")


@dataclass(frozen=True)
class OrganizedImage:
    source_path: Path
    dest_path: Path
    label: SeaStateLabel
    split: DatasetSplit
    is_augmented: bool


def discover_labeled_images(source_dir: Path) -> dict[SeaStateLabel, list[Path]]:
    """Expect `source_dir/{label}/*.jpg|png` and return images grouped by label."""
    by_label: dict[SeaStateLabel, list[Path]] = {}
    for label in SeaStateLabel:
        label_dir = source_dir / label.value
        if not label_dir.is_dir():
            continue
        images = sorted(p for p in label_dir.iterdir() if p.suffix.lower() in _IMAGE_EXTENSIONS)
        if images:
            by_label[label] = images
    return by_label


def assign_splits(
    images: list[Path], ratios: SplitRatios = SplitRatios(), seed: int = 42
) -> list[tuple[Path, DatasetSplit]]:
    """Deterministically shuffle and assign each image to a split, seeded for reproducibility."""
    shuffled = list(images)
    random.Random(seed).shuffle(shuffled)

    n = len(shuffled)
    n_train = round(n * ratios.train)
    n_val = round(n * ratios.validation)

    assigned: list[tuple[Path, DatasetSplit]] = []
    for i, path in enumerate(shuffled):
        if i < n_train:
            assigned.append((path, DatasetSplit.TRAIN))
        elif i < n_train + n_val:
            assigned.append((path, DatasetSplit.VALIDATION))
        else:
            assigned.append((path, DatasetSplit.TEST))
    return assigned


def organize_dataset(
    source_dir: Path,
    dest_dir: Path,
    ratios: SplitRatios = SplitRatios(),
    seed: int = 42,
    copy_files: bool = True,
) -> list[OrganizedImage]:
    """Organize `source_dir/{label}/*.jpg` into `dest_dir/{split}/{label}/*.jpg`.

    Set copy_files=False to only compute the plan (used in tests) without
    touching the filesystem.
    """
    by_label = discover_labeled_images(source_dir)
    organized: list[OrganizedImage] = []

    for label, images in by_label.items():
        for source_path, split in assign_splits(images, ratios, seed):
            dest_path = dest_dir / split.value / label.value / source_path.name
            if copy_files:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_path, dest_path)
            organized.append(
                OrganizedImage(
                    source_path=source_path,
                    dest_path=dest_path,
                    label=label,
                    split=split,
                    is_augmented=False,
                )
            )
    return organized


def organized_image_to_record(station_db_id: int | None, image: OrganizedImage) -> dict[str, Any]:
    return {
        "station_id": station_db_id,
        "file_path": str(image.dest_path),
        "captured_at": datetime.now(UTC),
        "split": image.split,
        "label": image.label,
        "source": "satellite",
        "is_augmented": image.is_augmented,
        "width_px": None,
        "height_px": None,
        "latitude": None,
        "longitude": None,
    }
