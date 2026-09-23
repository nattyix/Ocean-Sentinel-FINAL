"""Ingest real BOU geomagnetic observations from INTERMAGNET/BGS HAPI.

Run with:
    python -m scripts.ingest_geomagnetic_bou
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.geomagnetic import GeomagneticMeasurement
from app.models.sensor import SensorType
from app.services.ingestion.geomagnetic_ingestion import (
    BOU_LATITUDE,
    BOU_LONGITUDE,
    BOU_STATION_CODE,
    BOU_STATION_NAME,
    fetch_bou_readings,
    reading_to_record,
)
from app.services.storage import get_or_create_station


START = datetime(2023, 1, 4, 6, 0, tzinfo=UTC)
END = datetime(2023, 1, 4, 7, 5, tzinfo=UTC)


async def main() -> None:
    readings = await fetch_bou_readings(START, END)

    print("HAPI READINGS:", len(readings))

    if not readings:
        print("No readings returned.")
        return

    with SessionLocal() as db:
        station = get_or_create_station(
            db,
            station_code=BOU_STATION_CODE,
            name=BOU_STATION_NAME,
            sensor_type=SensorType.GEOMAGNETIC,
            latitude=BOU_LATITUDE,
            longitude=BOU_LONGITUDE,
            source="INTERMAGNET-BGS",
        )

        existing_timestamps = set(
            db.execute(
                select(GeomagneticMeasurement.timestamp).where(
                    GeomagneticMeasurement.station_id == station.id,
                    GeomagneticMeasurement.timestamp >= START,
                    GeomagneticMeasurement.timestamp <= END,
                )
            ).scalars().all()
        )

        records = []

        for reading in readings:
            if reading.timestamp in existing_timestamps:
                continue

            record = reading_to_record(
                station_db_id=station.id,
                reading=reading,
            )
            records.append(record)

        print("ALREADY IN DB:", len(readings) - len(records))
        print("NEW RECORDS:", len(records))

        if records:
            db.add_all(
                [
                    GeomagneticMeasurement(**record)
                    for record in records
                ]
            )
            db.commit()

        total_rows = db.execute(
            select(GeomagneticMeasurement).where(
                GeomagneticMeasurement.station_id == station.id,
                GeomagneticMeasurement.timestamp >= START,
                GeomagneticMeasurement.timestamp <= END,
            )
        ).scalars().all()

        print("DB ROWS IN WINDOW:", len(total_rows))

        if total_rows:
            ordered = sorted(total_rows, key=lambda row: row.timestamp)

            print("DB FIRST:", ordered[0].timestamp)
            print("DB LAST:", ordered[-1].timestamp)
            print(
                "DB SPAN MINUTES:",
                (
                    ordered[-1].timestamp - ordered[0].timestamp
                ).total_seconds() / 60,
            )

            print("SOURCE:", ordered[0].source)
            print("IS_FIXTURE:", ordered[0].is_fixture)


if __name__ == "__main__":
    asyncio.run(main())
