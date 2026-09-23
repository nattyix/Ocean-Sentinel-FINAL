"""Tests for app.services.preprocessing.cleaning."""

from app.services.preprocessing.cleaning import (
    drop_duplicate_records,
    fill_missing_numeric,
    normalize_ndbc_sentinels,
)


def test_drop_duplicate_records_keeps_first_occurrence() -> None:
    records = [
        {"station_id": 1, "timestamp": "t1", "value": "a"},
        {"station_id": 1, "timestamp": "t1", "value": "b"},
        {"station_id": 1, "timestamp": "t2", "value": "c"},
    ]
    result = drop_duplicate_records(records)
    assert len(result) == 2
    assert result[0]["value"] == "a"


def test_fill_missing_numeric_none_strategy_leaves_gaps() -> None:
    records = [{"x": 1.0}, {"x": None}, {"x": 3.0}]
    result = fill_missing_numeric(records, fields=("x",), strategy="none")
    assert result[1]["x"] is None


def test_fill_missing_numeric_forward_fill() -> None:
    records = [{"x": 1.0}, {"x": None}, {"x": None}, {"x": 4.0}, {"x": None}]
    result = fill_missing_numeric(records, fields=("x",), strategy="forward_fill")
    assert [r["x"] for r in result] == [1.0, 1.0, 1.0, 4.0, 4.0]


def test_fill_missing_numeric_rejects_unknown_strategy() -> None:
    import pytest

    with pytest.raises(ValueError, match="Unknown fill strategy"):
        fill_missing_numeric([{"x": 1.0}], fields=("x",), strategy="bogus")


def test_normalize_ndbc_sentinels_converts_missing_markers() -> None:
    records = [{"wave_height_m": 99.0}, {"wave_height_m": 2.1}, {"wave_height_m": "MM"}]
    result = normalize_ndbc_sentinels(records, fields=("wave_height_m",))
    assert [r["wave_height_m"] for r in result] == [None, 2.1, None]
