"""Tests for app.services.ingestion.image_dataset_organizer."""

from pathlib import Path

from app.models.image import DatasetSplit, SeaStateLabel
from app.services.ingestion.image_dataset_organizer import (
    SplitRatios,
    assign_splits,
    discover_labeled_images,
    organize_dataset,
)


def _make_source_tree(tmp_path: Path, n_calm: int = 10, n_rough: int = 6) -> Path:
    source = tmp_path / "source"
    for i in range(n_calm):
        d = source / "calm"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"calm_{i}.jpg").write_bytes(b"fake-image-bytes")
    for i in range(n_rough):
        d = source / "rough"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"rough_{i}.jpg").write_bytes(b"fake-image-bytes")
    return source


def test_discover_labeled_images_groups_by_label(tmp_path: Path) -> None:
    source = _make_source_tree(tmp_path)
    by_label = discover_labeled_images(source)
    assert SeaStateLabel.CALM in by_label
    assert len(by_label[SeaStateLabel.CALM]) == 10
    assert len(by_label[SeaStateLabel.ROUGH]) == 6


def test_assign_splits_covers_all_images_and_is_deterministic() -> None:
    images = [Path(f"img_{i}.jpg") for i in range(20)]
    result_a = assign_splits(images, seed=1)
    result_b = assign_splits(images, seed=1)
    assert result_a == result_b
    assert len(result_a) == 20


def test_assign_splits_respects_ratios_roughly() -> None:
    images = [Path(f"img_{i}.jpg") for i in range(100)]
    result = assign_splits(images, ratios=SplitRatios(train=0.7, validation=0.15, test=0.15))
    train_count = sum(1 for _, split in result if split == DatasetSplit.TRAIN)
    assert 65 <= train_count <= 75


def test_organize_dataset_copies_files_into_split_structure(tmp_path: Path) -> None:
    source = _make_source_tree(tmp_path, n_calm=10, n_rough=6)
    dest = tmp_path / "processed"

    organized = organize_dataset(source, dest, seed=1, copy_files=True)

    assert len(organized) == 16
    for image in organized:
        assert image.dest_path.exists()
        assert image.dest_path.parent.name == image.label.value
        assert image.dest_path.parent.parent.name == image.split.value


def test_organize_dataset_plan_only_does_not_touch_disk(tmp_path: Path) -> None:
    source = _make_source_tree(tmp_path, n_calm=4, n_rough=0)
    dest = tmp_path / "processed"

    organized = organize_dataset(source, dest, seed=1, copy_files=False)

    assert len(organized) == 4
    assert not dest.exists()
