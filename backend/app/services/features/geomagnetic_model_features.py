"""Runtime feature builder for the trained geomagnetic AI model.

This module intentionally mirrors the feature methodology used by
ml.geomagnetic.dataset:
- 1-minute BOU XYZF observations
- 60-observation trailing window
- no feature calculation across observation gaps
- Kp is not an inference feature
"""

from __future__ import annotations

from datetime import datetime

from app.models.geomagnetic import GeomagneticMeasurement
from ml.geomagnetic.dataset import FEATURE_COLUMNS

ROLLING_WINDOW = 60
MAX_GAP_SECONDS = 90.0


def build_geomagnetic_model_features(
    measurements: list[GeomagneticMeasurement],
) -> dict[str, float] | None:
    """Build the nine trained-model features for the latest measurement.

    Returns None when the latest observation does not have a complete,
    continuous 60-observation one-minute history.
    """
    if len(measurements) < ROLLING_WINDOW:
        return None

    ordered = sorted(measurements, key=lambda row: row.timestamp)
    window = ordered[-ROLLING_WINDOW:]

    for previous, current in zip(window, window[1:]):
        elapsed = (current.timestamp - previous.timestamp).total_seconds()
        if elapsed <= 0 or elapsed > MAX_GAP_SECONDS:
            return None

    latest = window[-1]
    previous = window[-2]

    intensities = [
        float(row.magnetic_intensity_nt)
        for row in window
    ]

    intensity_mean = sum(intensities) / ROLLING_WINDOW
    variance = sum(
        (value - intensity_mean) ** 2
        for value in intensities
    ) / ROLLING_WINDOW
    intensity_std = variance ** 0.5

    magnetic_change = (
        float(latest.magnetic_intensity_nt)
        - float(previous.magnetic_intensity_nt)
    )

    elapsed_minutes = (
        latest.timestamp - previous.timestamp
    ).total_seconds() / 60.0

    if elapsed_minutes <= 0:
        return None

    magnetic_rate = magnetic_change / elapsed_minutes

    features = {
        "magnetic_intensity_nt": float(latest.magnetic_intensity_nt),
        "magnetic_x_nt": float(latest.magnetic_x_nt),
        "magnetic_y_nt": float(latest.magnetic_y_nt),
        "magnetic_z_nt": float(latest.magnetic_z_nt),
        "magnetic_change_nt": magnetic_change,
        "magnetic_rate_nt_per_min": magnetic_rate,
        "intensity_rolling_mean_nt": intensity_mean,
        "intensity_rolling_std_nt": intensity_std,
        "intensity_deviation_from_rolling_mean_nt": (
            float(latest.magnetic_intensity_nt) - intensity_mean
        ),
    }

    if tuple(features.keys()) != tuple(FEATURE_COLUMNS):
        raise ValueError(
            "Geomagnetic runtime feature order does not match "
            f"the trained feature contract: {FEATURE_COLUMNS}"
        )

    return features
