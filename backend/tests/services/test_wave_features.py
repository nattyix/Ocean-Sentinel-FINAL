"""Tests for app.services.features.wave_features."""

from datetime import UTC, datetime, timedelta

from app.services.features.wave_features import compute_wave_energy, compute_wave_features


def test_compute_wave_energy_none_inputs() -> None:
    assert compute_wave_energy(None, 9.0) is None
    assert compute_wave_energy(2.0, None) is None


def test_compute_wave_energy_scales_with_height_squared() -> None:
    e1 = compute_wave_energy(2.0, 10.0)
    e2 = compute_wave_energy(4.0, 10.0)
    assert e1 is not None and e2 is not None
    assert round(e2 / e1, 4) == 4.0  # energy ~ H^2, doubling height quadruples energy


def test_compute_wave_features_shape_matches_input_length() -> None:
    t0 = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    timestamps = [t0 + timedelta(minutes=30 * i) for i in range(6)]
    heights = [2.0, 2.1, 2.2, 2.3, 2.4, 2.5]
    periods = [9.0] * 6
    pressure = [1015.0, 1015.1, 1015.2, 1015.3, 1015.4, 1015.5]
    wind = [8.0] * 6

    features = compute_wave_features(timestamps, heights, periods, pressure, wind, rolling_window=3)

    assert len(features) == 6
    assert features[0]["wave_height_rolling_mean_m"] is None
    assert features[2]["wave_height_rolling_mean_m"] is not None
    assert features[1]["pressure_trend_hpa_per_hr"] is not None
