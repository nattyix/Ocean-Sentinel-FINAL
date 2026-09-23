"""Timestamp, coordinate, and feature-scaling normalization."""

from datetime import UTC, datetime


def normalize_timestamp(value: datetime | str) -> datetime:
    """Coerce any timestamp input to a timezone-aware UTC datetime.

    NDBC files are UTC but naive; user-supplied filters may be naive too.
    Everything in the pipeline standardizes on aware-UTC to avoid silent
    off-by-timezone bugs when comparing across sources.
    """
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def normalize_coordinates(latitude: float, longitude: float) -> tuple[float, float]:
    """Clamp/wrap coordinates into valid ranges.

    Latitude is clamped to [-90, 90]; longitude is wrapped into (-180, 180]
    rather than clamped, since raw sources sometimes report 0-360.
    """
    clamped_lat = max(-90.0, min(90.0, latitude))
    wrapped_lon = ((longitude + 180.0) % 360.0) - 180.0
    return clamped_lat, wrapped_lon


def min_max_scale(
    values: list[float | None], feature_min: float, feature_max: float
) -> list[float | None]:
    """Scale values into [0, 1] given a known/expected feature range.

    Uses a fixed, domain-known range (e.g. Kp index is always 0-9) rather
    than fitting min/max from the batch, so scaling is stable across
    batches and doesn't shift as new data arrives.
    """
    if feature_max <= feature_min:
        raise ValueError("feature_max must be greater than feature_min")
    span = feature_max - feature_min
    return [None if v is None else (v - feature_min) / span for v in values]
