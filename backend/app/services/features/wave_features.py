"""Wave-pillar feature engineering.

Wave energy uses the standard deep-water linear wave theory
approximation E ∝ H² · T (energy flux density is proportional to
significant wave height squared times period), scaled by a constant
that keeps values in a convenient range for the model rather than
true physical units (J/m²) — documented here since the scaling choice
is otherwise non-obvious.
"""

from datetime import datetime

from app.services.features.temporal import rate_of_change_per_hour, rolling_mean, rolling_std

# Standard oceanographic approximation: E = (1/16) * rho * g * H^2, simplified to a unitless scale.
_WAVE_ENERGY_SCALE = 1.0 / 16.0


def compute_wave_energy(wave_height_m: float | None, period_s: float | None) -> float | None:
    if wave_height_m is None or period_s is None:
        return None
    return _WAVE_ENERGY_SCALE * (wave_height_m**2) * period_s


def compute_wave_features(
    timestamps: list[datetime],
    wave_height_m: list[float | None],
    dominant_period_s: list[float | None],
    atmospheric_pressure_hpa: list[float | None],
    wind_speed_mps: list[float | None],
    rolling_window: int = 5,
) -> list[dict[str, float | None]]:
    """Compute the full wave feature set for an ordered station timeseries."""
    height_mean = rolling_mean(wave_height_m, rolling_window)
    height_std = rolling_std(wave_height_m, rolling_window)
    pressure_trend = rate_of_change_per_hour(timestamps, atmospheric_pressure_hpa)
    wind_trend = rate_of_change_per_hour(timestamps, wind_speed_mps)
    energy = [
        compute_wave_energy(h, t) for h, t in zip(wave_height_m, dominant_period_s, strict=True)
    ]

    return [
        {
            "wave_height_rolling_mean_m": height_mean[i],
            "wave_height_rolling_std_m": height_std[i],
            "wave_energy": energy[i],
            "pressure_trend_hpa_per_hr": pressure_trend[i],
            "wind_trend_mps_per_hr": wind_trend[i],
        }
        for i in range(len(timestamps))
    ]
