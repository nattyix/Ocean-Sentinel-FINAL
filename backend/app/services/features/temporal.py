"""Rolling-window and trend features shared across pillars.

Pure functions over ordered (timestamp, value) sequences — pillar-specific
modules (wave_features, geomagnetic_features, ...) call these rather than
reimplementing rolling-window math per pillar.
"""

import math
from datetime import datetime
from statistics import mean, pstdev


def _is_missing(value: float | None) -> bool:
    """True for None or NaN.

    Real missing-value handling: `pandas.DataFrame.from_records` silently
    converts Python `None` to float `NaN` for numeric columns (a float
    column can't hold `None` natively), so any real-world data that passes
    through a DataFrame — genuine equipment gaps in real NDBC readings, for
    example — can hand these functions NaN instead of None even though
    upstream code only ever produces None. Checking for both here, once,
    is more robust than expecting every caller to normalize NaN back to
    None first. Caught via a real training run on real (not synthetic)
    data, where CPython's `statistics.pstdev` crashes outright on NaN
    input rather than silently misbehaving.
    """
    return value is None or (isinstance(value, float) and math.isnan(value))


def rolling_mean(values: list[float | None], window: int) -> list[float | None]:
    """Trailing rolling mean; None while fewer than `window` non-missing values are available."""
    result: list[float | None] = []
    buffer: list[float] = []
    for value in values:
        if not _is_missing(value):
            buffer.append(value)  # type: ignore[arg-type]
        window_slice = buffer[-window:]
        result.append(mean(window_slice) if len(window_slice) >= window else None)
    return result


def rolling_std(values: list[float | None], window: int) -> list[float | None]:
    """Trailing rolling population std-dev; None while fewer than `window` non-missing values."""
    result: list[float | None] = []
    buffer: list[float] = []
    for value in values:
        if not _is_missing(value):
            buffer.append(value)  # type: ignore[arg-type]
        window_slice = buffer[-window:]
        result.append(pstdev(window_slice) if len(window_slice) >= window else None)
    return result


def rate_of_change_per_hour(
    timestamps: list[datetime], values: list[float | None]
) -> list[float | None]:
    """Change in value per hour relative to the previous non-missing reading."""
    if len(timestamps) != len(values):
        raise ValueError("timestamps and values must be the same length")

    result: list[float | None] = [None] * len(values)
    prev_index: int | None = None
    for i, value in enumerate(values):
        if _is_missing(value):
            continue
        if prev_index is not None:
            prev_value = values[prev_index]
            elapsed_hours = (timestamps[i] - timestamps[prev_index]).total_seconds() / 3600
            if not _is_missing(prev_value) and elapsed_hours > 0:
                result[i] = (value - prev_value) / elapsed_hours  # type: ignore[operator]
        prev_index = i
    return result


def time_of_day_features(timestamps: list[datetime]) -> list[dict[str, float]]:
    """Cyclic sin/cos encoding of hour-of-day, for models needing periodicity, not a raw hour."""
    features: list[dict[str, float]] = []
    for ts in timestamps:
        hour_fraction = ts.hour / 24 + ts.minute / 1440
        angle = 2 * math.pi * hour_fraction
        features.append({"hour_sin": math.sin(angle), "hour_cos": math.cos(angle)})
    return features
