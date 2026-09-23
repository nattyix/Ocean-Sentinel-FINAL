"""Tests for app.services.preprocessing.outliers."""

from app.services.preprocessing.outliers import (
    PlausibleRange,
    flag_out_of_range,
    null_out_of_range,
)

_RANGES = (PlausibleRange("wave_height_m", 0.0, 30.0),)


def test_flag_out_of_range_returns_only_violating_records() -> None:
    records = [{"wave_height_m": 2.0}, {"wave_height_m": 500.0}, {"wave_height_m": None}]
    flagged = flag_out_of_range(records, _RANGES)
    assert len(flagged) == 1
    assert flagged[0]["wave_height_m"] == 500.0


def test_null_out_of_range_preserves_row_count_and_nulls_bad_field() -> None:
    records = [{"wave_height_m": 2.0}, {"wave_height_m": -5.0}]
    cleaned = null_out_of_range(records, _RANGES)
    assert len(cleaned) == 2
    assert cleaned[0]["wave_height_m"] == 2.0
    assert cleaned[1]["wave_height_m"] is None
