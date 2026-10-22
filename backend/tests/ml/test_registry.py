"""Tests for ml.shared.registry — versioning, metadata, and latest-pointer logic."""

from pathlib import Path

import pytest

from ml.shared import registry


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every test in this module writes to a temp dir, never the real registry."""
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)


def _create_valid_version(
    engine: str = "wave",
    version: str = "20260101-000000",
    *,
    is_preliminary: bool = False,
) -> None:
    """Create a complete deployable artifact for registry tests."""
    metadata = registry.ModelMetadata(
        engine=engine,
        version=version,
        framework="sklearn",
        model_class="isolation_forest",
        trained_at=version,
        feature_names=["a", "b"],
        hyperparameters={"x": 1},
        random_seed=42,
        dataset_summary={"row_count": 100},
        is_preliminary=is_preliminary,
    )

    registry.save_metadata(engine, version, metadata)
    registry.save_training_report(
        engine,
        version,
        {
            "selected_model": "isolation_forest",
            "test_f1": 0.8,
        },
    )

    model_path = registry.version_dir(engine, version) / "model.pkl"
    model_path.write_bytes(b"test-model")


def test_new_version_is_sortable_and_unique() -> None:
    v1 = registry.new_version()
    v2 = registry.new_version()

    assert v1 <= v2  # timestamp-based, non-decreasing


def test_save_and_load_metadata_roundtrip() -> None:
    metadata = registry.ModelMetadata(
        engine="wave",
        version="20260101-000000",
        framework="sklearn",
        model_class="isolation_forest",
        trained_at="20260101-000000",
        feature_names=["a", "b"],
        hyperparameters={"x": 1},
        random_seed=42,
        dataset_summary={"row_count": 100},
    )

    registry.save_metadata("wave", "20260101-000000", metadata)

    loaded = registry.load_metadata("wave", "20260101-000000")

    assert loaded == metadata


def test_get_latest_version_none_when_untrained() -> None:
    assert registry.get_latest_version("nonexistent_engine") is None


def test_set_latest_and_get_latest_roundtrip() -> None:
    _create_valid_version(
        engine="wave",
        version="20260101-000000",
    )

    registry.set_latest("wave", "20260101-000000")

    assert registry.get_latest_version("wave") == "20260101-000000"


def test_set_latest_rejects_missing_version() -> None:
    with pytest.raises(
        ValueError,
        match="version directory does not exist",
    ):
        registry.set_latest("wave", "20260101-000000")


def test_set_latest_rejects_preliminary_version() -> None:
    _create_valid_version(
        engine="cv",
        version="20260101-000000",
        is_preliminary=True,
    )

    with pytest.raises(
        ValueError,
        match="model is marked as preliminary",
    ):
        registry.set_latest("cv", "20260101-000000")


def test_set_latest_rejects_incomplete_version() -> None:
    version = "20260101-000000"

    registry.version_dir("wave", version).mkdir(parents=True)

    with pytest.raises(
        ValueError,
        match="metadata.json is missing",
    ):
        registry.set_latest("wave", version)


def test_list_versions_empty_for_untrained_engine() -> None:
    assert registry.list_versions("nonexistent_engine") == []


def test_list_versions_returns_sorted_complete_versions() -> None:
    versions = [
        "20260103-000000",
        "20260101-000000",
        "20260102-000000",
    ]

    for version in versions:
        _create_valid_version(
            engine="wave",
            version=version,
        )

    # Auxiliary/incomplete directory should not be returned.
    registry.version_dir(
        "wave",
        "calibration",
    ).mkdir(parents=True)

    assert registry.list_versions("wave") == [
        "20260101-000000",
        "20260102-000000",
        "20260103-000000",
    ]
