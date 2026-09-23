"""Tests for the trained-model geomagnetic feature builder."""

from datetime import UTC, datetime, timedelta

from app.services.features.geomagnetic_model_features import (
    ROLLING_WINDOW,
    build_geomagnetic_model_features,
)


class Measurement:
    def __init__(
        self,
        timestamp: datetime,
        intensity: float,
        x: float = 20_000.0,
        y: float = 3_000.0,
        z: float = 47_000.0,
    ) -> None:
        self.timestamp = timestamp
        self.magnetic_intensity_nt = intensity
        self.magnetic_x_nt = x
        self.magnetic_y_nt = y
        self.magnetic_z_nt = z


def test_requires_complete_60_observation_window() -> None:
    t0 = datetime(2023, 1, 1, tzinfo=UTC)

    measurements = [
        Measurement(t0 + timedelta(minutes=i), 51_000.0)
        for i in range(ROLLING_WINDOW - 1)
    ]

    assert build_geomagnetic_model_features(measurements) is None


def test_builds_exact_nine_model_features() -> None:
    t0 = datetime(2023, 1, 1, tzinfo=UTC)

    measurements = [
        Measurement(
            t0 + timedelta(minutes=i),
            51_000.0 + i * 0.1,
            x=20_000.0 + i,
            y=3_000.0 + i,
            z=47_000.0 + i,
        )
        for i in range(ROLLING_WINDOW)
    ]

    features = build_geomagnetic_model_features(measurements)

    assert features is not None
    assert len(features) == 9
    assert list(features) == [
        "magnetic_intensity_nt",
        "magnetic_x_nt",
        "magnetic_y_nt",
        "magnetic_z_nt",
        "magnetic_change_nt",
        "magnetic_rate_nt_per_min",
        "intensity_rolling_mean_nt",
        "intensity_rolling_std_nt",
        "intensity_deviation_from_rolling_mean_nt",
    ]


def test_rejects_observation_gap() -> None:
    t0 = datetime(2023, 1, 1, tzinfo=UTC)

    measurements = [
        Measurement(t0 + timedelta(minutes=i), 51_000.0)
        for i in range(30)
    ]

    measurements.extend(
        Measurement(t0 + timedelta(minutes=31 + i), 51_000.0)
        for i in range(30)
    )

    assert build_geomagnetic_model_features(measurements) is None


def test_rate_is_per_minute_for_one_minute_observations() -> None:
    t0 = datetime(2023, 1, 1, tzinfo=UTC)

    measurements = [
        Measurement(
            t0 + timedelta(minutes=i),
            51_000.0 + i,
        )
        for i in range(ROLLING_WINDOW)
    ]

    features = build_geomagnetic_model_features(measurements)

    assert features is not None
    assert features["magnetic_change_nt"] == 1.0
    assert features["magnetic_rate_nt_per_min"] == 1.0


def test_rolling_features_use_trailing_60_observations() -> None:
    t0 = datetime(2023, 1, 1, tzinfo=UTC)

    measurements = [
        Measurement(t0 + timedelta(minutes=i), 51_000.0)
        for i in range(ROLLING_WINDOW - 1)
    ]
    measurements.append(
        Measurement(
            t0 + timedelta(minutes=ROLLING_WINDOW - 1),
            51_060.0,
        )
    )

    features = build_geomagnetic_model_features(measurements)

    assert features is not None
    assert features["intensity_rolling_mean_nt"] == 51_001.0
    assert features["intensity_deviation_from_rolling_mean_nt"] == 59.0
