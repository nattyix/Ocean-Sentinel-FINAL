"""Tests for ml.wave.dataset — pure functions, no training required."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from ml.wave.dataset import chronological_split, label_statistical_extremes, load_wave_dataset

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "wave_synthetic"


def test_load_wave_dataset_from_fixture() -> None:
    dataset = load_wave_dataset(FIXTURE_DIR)
    assert len(dataset.frame) > 0
    assert "wave_height_m" in dataset.frame.columns
    assert "wave_energy" in dataset.frame.columns  # engineered feature present


def test_load_wave_dataset_raises_on_empty_dir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="No NDBC"):
        load_wave_dataset(tmp_path)


def test_label_statistical_extremes_finds_injected_spike() -> None:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    heights = [2.0] * 20 + [8.0] + [2.0] * 20  # one clear spike in an otherwise flat series
    df = pd.DataFrame(
        {
            "timestamp": [base + timedelta(hours=i) for i in range(len(heights))],
            "wave_height_m": heights,
        }
    )
    labels = label_statistical_extremes(df, std_threshold=3.0, window=10)
    assert labels[20] == 1  # the spike itself is flagged
    assert labels.sum() >= 1


def test_label_statistical_extremes_flat_series_has_no_positives() -> None:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    df = pd.DataFrame(
        {
            "timestamp": [base + timedelta(hours=i) for i in range(30)],
            "wave_height_m": [2.0] * 30,
        }
    )
    labels = label_statistical_extremes(df, window=10)
    assert labels.sum() == 0


def test_chronological_split_preserves_order_and_size() -> None:
    df = pd.DataFrame({"x": range(100)})
    train, val, test = chronological_split(df, train_frac=0.7, val_frac=0.15)
    assert len(train) == 70
    assert len(val) == 15
    assert len(test) == 15
    assert train["x"].max() < val["x"].min()
    assert val["x"].max() < test["x"].min()
