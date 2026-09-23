"""Tests for app.services.ingestion.emag2_loader."""

from datetime import UTC, datetime
from pathlib import Path

from app.services.ingestion.emag2_loader import grid_point_to_record, load_emag2_csv

FIXTURE_PATH = Path(__file__).resolve().parent.parent.parent / "fixtures" / "emag2_sample_grid.csv"


def test_load_emag2_csv_parses_all_rows() -> None:
    points = load_emag2_csv(FIXTURE_PATH)
    assert len(points) == 10


def test_load_emag2_csv_normalizes_coordinates() -> None:
    points = load_emag2_csv(FIXTURE_PATH)
    for p in points:
        assert -90.0 <= p.latitude <= 90.0
        assert -180.0 <= p.longitude <= 180.0


def test_grid_point_to_record_derives_intensity_from_anomaly() -> None:
    points = load_emag2_csv(FIXTURE_PATH)
    now = datetime(2026, 7, 15, tzinfo=UTC)
    record = grid_point_to_record(station_db_id=1, point=points[0], observed_at=now)
    assert record["magnetic_intensity_nt"] == 50_000.0 + points[0].magnetic_anomaly_nt
    assert record["timestamp"] == now
    assert record["source"] == "EMAG2"
