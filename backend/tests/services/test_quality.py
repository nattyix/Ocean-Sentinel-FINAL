"""Tests for app.services.preprocessing.quality."""

from app.services.preprocessing.outliers import PlausibleRange
from app.services.preprocessing.quality import (
    build_report,
    check_no_duplicate_keys,
    check_non_empty,
    check_required_fields_present,
    check_within_plausible_range,
)


def test_check_non_empty() -> None:
    assert check_non_empty([{"a": 1}]).passed is True
    assert check_non_empty([]).passed is False


def test_check_no_duplicate_keys() -> None:
    records = [
        {"station_id": 1, "timestamp": "t1"},
        {"station_id": 1, "timestamp": "t1"},
    ]
    result = check_no_duplicate_keys(records)
    assert result.passed is False
    assert "1 duplicate" in result.detail


def test_check_within_plausible_range() -> None:
    ranges = (PlausibleRange("wave_height_m", 0.0, 30.0),)
    records = [{"wave_height_m": 2.0}, {"wave_height_m": 999.0}]
    result = check_within_plausible_range(records, ranges)
    assert result.passed is False


def test_check_required_fields_present() -> None:
    records = [{"station_id": 1}, {"station_id": None}]
    result = check_required_fields_present(records, required=("station_id",))
    assert result.passed is False
    assert "1 missing" in result.detail


def test_build_report_all_passed() -> None:
    checks = [check_non_empty([{"a": 1}]), check_no_duplicate_keys([{"a": 1}])]
    report = build_report("wave", checks)
    assert report.all_passed is True
    assert report.pillar == "wave"
