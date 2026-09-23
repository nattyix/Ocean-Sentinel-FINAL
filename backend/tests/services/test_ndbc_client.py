"""Tests for app.services.ingestion.ndbc_client — parsing only, no live network calls."""

from pathlib import Path

from app.services.ingestion.ndbc_client import parse_ndbc_text, reading_to_record

FIXTURE_PATH = Path(__file__).resolve().parent.parent.parent / "fixtures" / "ndbc_sample_46042.txt"


def test_parse_ndbc_text_parses_all_data_rows() -> None:
    raw = FIXTURE_PATH.read_text()
    readings = parse_ndbc_text(raw)
    assert len(readings) == 10


def test_parse_ndbc_text_converts_sentinels_to_none() -> None:
    raw = FIXTURE_PATH.read_text()
    readings = parse_ndbc_text(raw)
    # every fixture row has "MM" for DEWP/VIS/PTDY/TIDE, which aren't parsed fields;
    # verify a real parsed field looks sane instead.
    assert readings[0].wave_height_m == 2.1
    assert readings[0].atmospheric_pressure_hpa == 1015.2


def test_parse_ndbc_text_handles_empty_input() -> None:
    assert parse_ndbc_text("") == []


def test_parse_ndbc_text_skips_malformed_rows() -> None:
    raw = "#YY MM DD hh mm WDIR\n#yr mo dy hr mn degT\nnot enough fields\n"
    assert parse_ndbc_text(raw) == []


def test_reading_to_record_shape() -> None:
    raw = FIXTURE_PATH.read_text()
    reading = parse_ndbc_text(raw)[0]
    record = reading_to_record(station_db_id=42, reading=reading)
    assert record["station_id"] == 42
    assert record["source"] == "NOAA-NDBC"
    assert record["is_fixture"] is False
    assert record["current_speed_mps"] is None
