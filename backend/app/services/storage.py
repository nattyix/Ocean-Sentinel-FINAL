"""Generic DB storage helpers used by every pillar's ingestion pipeline."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.orm import DeclarativeBase, Session

from app.models.sensor import SensorMetadata, SensorType


def get_or_create_station(
    db: Session,
    *,
    station_code: str,
    name: str,
    sensor_type: SensorType,
    latitude: float,
    longitude: float,
    source: str,
) -> SensorMetadata:
    """Idempotently fetch or create a station, bumping `last_seen` on each call."""
    station = db.execute(
        select(SensorMetadata).where(SensorMetadata.station_code == station_code)
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if station is None:
        station = SensorMetadata(
            station_code=station_code,
            name=name,
            sensor_type=sensor_type,
            latitude=latitude,
            longitude=longitude,
            source=source,
            first_seen=now,
            last_seen=now,
        )
        db.add(station)
        db.flush()
    else:
        station.last_seen = now

    return station


def bulk_insert(db: Session, model: type[DeclarativeBase], records: list[dict[str, Any]]) -> int:
    """Bulk-insert a list of plain dict records for the given ORM model. Returns count inserted."""
    if not records:
        return 0
    db.execute(insert(model), records)
    return len(records)
