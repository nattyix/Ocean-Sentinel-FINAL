"""Tests for app.services.preprocessing.normalization."""

from datetime import UTC, datetime

import pytest

from app.services.preprocessing.normalization import (
    min_max_scale,
    normalize_coordinates,
    normalize_timestamp,
)


def test_normalize_timestamp_adds_utc_to_naive() -> None:
    result = normalize_timestamp(datetime(2026, 7, 15, 12, 0, 0))
    assert result.tzinfo is not None
    assert result.utcoffset().total_seconds() == 0


def test_normalize_timestamp_converts_aware_to_utc() -> None:
    from datetime import timedelta, timezone

    ist = timezone(timedelta(hours=5, minutes=30))
    result = normalize_timestamp(datetime(2026, 7, 15, 12, 0, 0, tzinfo=ist))
    assert result.tzinfo == UTC
    assert result.hour == 6
    assert result.minute == 30


def test_normalize_timestamp_parses_iso_string() -> None:
    result = normalize_timestamp("2026-07-15T12:00:00Z")
    assert result.tzinfo is not None


def test_normalize_coordinates_clamps_latitude() -> None:
    lat, _ = normalize_coordinates(95.0, 0.0)
    assert lat == 90.0
    lat, _ = normalize_coordinates(-95.0, 0.0)
    assert lat == -90.0


def test_normalize_coordinates_wraps_longitude_from_0_360() -> None:
    _, lon = normalize_coordinates(0.0, 270.0)
    assert lon == -90.0


def test_min_max_scale_scales_into_unit_range() -> None:
    result = min_max_scale([0.0, 4.5, 9.0], feature_min=0.0, feature_max=9.0)
    assert result == [0.0, 0.5, 1.0]


def test_min_max_scale_preserves_none() -> None:
    result = min_max_scale([None, 5.0], feature_min=0.0, feature_max=10.0)
    assert result[0] is None
    assert result[1] == 0.5


def test_min_max_scale_rejects_invalid_range() -> None:
    with pytest.raises(ValueError, match="feature_max must be greater"):
        min_max_scale([1.0], feature_min=5.0, feature_max=5.0)
