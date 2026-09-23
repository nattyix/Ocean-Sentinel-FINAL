"""Tests for app.services.features.temporal."""

from datetime import UTC, datetime, timedelta

from app.services.features.temporal import (
    rate_of_change_per_hour,
    rolling_mean,
    rolling_std,
    time_of_day_features,
)


def test_rolling_mean_requires_full_window() -> None:
    result = rolling_mean([1.0, 2.0, 3.0], window=3)
    assert result == [None, None, 2.0]


def test_rolling_mean_skips_nones_in_buffer() -> None:
    result = rolling_mean([1.0, None, 3.0, 5.0], window=2)
    # buffer only accumulates non-null values: [1] -> [1] -> [1,3] -> [3,5]
    assert result[-1] == 4.0


def test_rolling_std_requires_full_window() -> None:
    result = rolling_std([1.0, 1.0, 1.0], window=3)
    assert result[-1] == 0.0


def test_rate_of_change_per_hour_computes_slope() -> None:
    t0 = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    timestamps = [t0, t0 + timedelta(hours=2)]
    values = [10.0, 14.0]
    result = rate_of_change_per_hour(timestamps, values)
    assert result[0] is None
    assert result[1] == 2.0


def test_rate_of_change_per_hour_mismatched_lengths_raises() -> None:
    import pytest

    with pytest.raises(ValueError, match="same length"):
        rate_of_change_per_hour([datetime.now(UTC)], [1.0, 2.0])


def test_time_of_day_features_midnight_and_noon() -> None:
    midnight = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    noon = datetime(2026, 7, 15, 12, 0, tzinfo=UTC)
    features = time_of_day_features([midnight, noon])
    assert features[0]["hour_sin"] == 0.0
    assert round(features[0]["hour_cos"], 4) == 1.0
    assert round(features[1]["hour_cos"], 4) == -1.0
