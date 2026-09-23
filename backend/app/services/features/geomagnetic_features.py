"""Geomagnetic-pillar feature engineering."""

from datetime import datetime

from app.services.features.temporal import rate_of_change_per_hour, rolling_mean

# Quiet-day baseline intensity used to score deviation. In production this
# would be a per-station rolling baseline; a fixed reference keeps Sprint 2's
# feature contract stable while that baseline-estimation logic is added
# alongside the geomagnetic model in Sprint 3.
_QUIET_BASELINE_NT = 50_000.0


def compute_magnetic_deviation_score(magnetic_intensity_nt: float | None) -> float | None:
    """Normalized absolute deviation from the quiet-day baseline intensity."""
    if magnetic_intensity_nt is None:
        return None
    return abs(magnetic_intensity_nt - _QUIET_BASELINE_NT) / _QUIET_BASELINE_NT


def compute_geomagnetic_features(
    timestamps: list[datetime],
    magnetic_intensity_nt: list[float | None],
    kp_index: list[float | None],
    rolling_window: int = 5,
) -> list[dict[str, float | None]]:
    intensity_mean = rolling_mean(magnetic_intensity_nt, rolling_window)
    kp_trend = rate_of_change_per_hour(timestamps, kp_index)
    deviation = [compute_magnetic_deviation_score(v) for v in magnetic_intensity_nt]

    return [
        {
            "magnetic_deviation_score": deviation[i],
            "kp_rate_of_change": kp_trend[i],
            "intensity_rolling_mean_nt": intensity_mean[i],
        }
        for i in range(len(timestamps))
    ]
