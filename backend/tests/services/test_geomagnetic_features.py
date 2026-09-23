"""Tests for app.services.features.geomagnetic_features."""

from datetime import UTC, datetime, timedelta

from app.services.features.geomagnetic_features import (
    compute_geomagnetic_features,
    compute_magnetic_deviation_score,
)


def test_compute_magnetic_deviation_score_none() -> None:
    assert compute_magnetic_deviation_score(None) is None


def test_compute_magnetic_deviation_score_zero_at_baseline() -> None:
    assert compute_magnetic_deviation_score(50_000.0) == 0.0


def test_compute_magnetic_deviation_score_positive_deviation() -> None:
    score = compute_magnetic_deviation_score(55_000.0)
    assert score == 0.1


def test_compute_geomagnetic_features_shape() -> None:
    t0 = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    timestamps = [t0 + timedelta(hours=i) for i in range(4)]
    intensity = [50_000.0, 50_100.0, 49_900.0, 51_000.0]
    kp = [2.0, 3.0, 2.5, 6.0]

    features = compute_geomagnetic_features(timestamps, intensity, kp, rolling_window=2)

    assert len(features) == 4
    assert features[0]["kp_rate_of_change"] is None
    assert features[1]["kp_rate_of_change"] == 1.0
    assert features[3]["magnetic_deviation_score"] is not None
