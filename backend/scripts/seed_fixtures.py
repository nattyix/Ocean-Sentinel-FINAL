"""Seed the database with small, clearly-labeled fixture datasets.

Purpose: let the API, frontend inspection pages, and CI have something
to display/test against without requiring live network access to NOAA
NDBC/SWPC on every run. Every row inserted here is tagged `is_fixture=True`
(wave/geomagnetic) or `is_simulated=True` (communication, always true
regardless of source per the SDD) so it's never confused with real
ingested data in the dataset status / quality reports.

Run with: python -m scripts.seed_fixtures
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from app.db.session import SessionLocal
from app.services.ingestion.comm_simulator import (
    CommSimulatorConfig,
    event_to_record,
    generate_comm_series,
)
from app.services.ingestion.emag2_loader import grid_point_to_record, load_emag2_csv
from app.services.ingestion.ndbc_client import parse_ndbc_text, reading_to_record
from app.services.pipeline import (
    run_communication_pipeline,
    run_geomagnetic_pipeline,
    run_wave_pipeline,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def seed_wave_fixture() -> None:
    raw_text = (FIXTURES_DIR / "ndbc_sample_46042.txt").read_text()
    readings = parse_ndbc_text(raw_text)
    records = [reading_to_record(station_db_id=0, reading=r) for r in readings]
    for record in records:
        record["is_fixture"] = True
        record["source"] = "NOAA-NDBC-fixture"

    with SessionLocal() as db:
        run = run_wave_pipeline(
            db,
            station_code="46042",
            station_name="Monterey Bay",
            latitude=36.785,
            longitude=-122.398,
            raw_records=records,
        )
        print(f"[wave] {run.summary()}")


def seed_geomagnetic_fixture() -> None:
    points = load_emag2_csv(FIXTURES_DIR / "emag2_sample_grid.csv")
    now = datetime.now(UTC)
    records = [grid_point_to_record(station_db_id=0, point=p, observed_at=now) for p in points]
    for record, point in zip(records, points, strict=True):
        record["is_fixture"] = True
        record["source"] = "EMAG2-fixture"
        record["kp_index"] = 2.3  # representative quiet-day value for the fixture

    with SessionLocal() as db:
        run = run_geomagnetic_pipeline(
            db,
            station_code="EMAG2-GRID-01",
            station_name="Monterey Bay Grid Sample",
            latitude=points[0].latitude,
            longitude=points[0].longitude,
            raw_records=records,
        )
        print(f"[geomagnetic] {run.summary()}")


def seed_communication_fixture() -> None:
    events = generate_comm_series(
        start=datetime.now(UTC),
        count=50,
        config=CommSimulatorConfig(),
        seed=42,
    )
    records = [event_to_record(station_db_id=0, event=e) for e in events]

    with SessionLocal() as db:
        run = run_communication_pipeline(
            db,
            station_code="COMM-RELAY-01",
            station_name="Monterey Bay Comm Relay",
            latitude=36.8,
            longitude=-122.0,
            raw_records=records,
        )
        print(f"[communication] {run.summary()}")


def main() -> None:
    seed_wave_fixture()
    seed_geomagnetic_fixture()
    seed_communication_fixture()
    print("Fixture seeding complete.")


if __name__ == "__main__":
    main()
