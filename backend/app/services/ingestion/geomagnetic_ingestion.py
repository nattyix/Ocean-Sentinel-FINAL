"""INTERMAGNET/BGS HAPI geomagnetic ingestion client.

Fetches real BOU (Boulder) 1-minute XYZF observations from the
INTERMAGNET/BGS HAPI service and converts them into the database
record shape used by the Ocean Sentinel storage layer.

Source:
    BOU definitive PT1M XYZF
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

from app.services.preprocessing.normalization import normalize_timestamp

HAPI_BASE_URL = "https://imag-data.bgs.ac.uk/GIN_V1/hapi"

BOU_DATASET_ID = "bou/definitive/PT1M/xyzf"

BOU_LATITUDE = 40.14
BOU_LONGITUDE = -105.24
BOU_STATION_CODE = "BOU"
BOU_STATION_NAME = "Boulder Geomagnetic Observatory"

_MISSING_VALUES = {
    "",
    "99999",
    "99999.0",
    "99999.00",
    "999999",
    "999999.0",
}


@dataclass(frozen=True)
class GeomagneticReading:
    """One BOU 1-minute XYZF observation."""

    timestamp: datetime
    magnetic_x_nt: float
    magnetic_y_nt: float
    magnetic_z_nt: float
    magnetic_intensity_nt: float


def _parse_value(value: str) -> float | None:
    """Convert a HAPI numeric field to float, treating sentinels as missing."""
    value = value.strip()

    if value in _MISSING_VALUES:
        return None

    try:
        return float(value)
    except ValueError:
        return None


def parse_hapi_csv(raw_text: str) -> list[GeomagneticReading]:
    """Parse a HAPI CSV response containing timestamp, X, Y, Z and F."""
    lines = [line for line in raw_text.splitlines() if line.strip()]

    if not lines:
        return []

    reader = csv.reader(io.StringIO("\n".join(lines)))

    readings: list[GeomagneticReading] = []

    for row in reader:
        if len(row) < 5:
            continue

        try:
            timestamp = normalize_timestamp(row[0])

            x = _parse_value(row[1])
            y = _parse_value(row[2])
            z = _parse_value(row[3])
            f = _parse_value(row[4])

            if x is None or y is None or z is None or f is None:
                continue

            readings.append(
                GeomagneticReading(
                    timestamp=timestamp,
                    magnetic_x_nt=x,
                    magnetic_y_nt=y,
                    magnetic_z_nt=z,
                    magnetic_intensity_nt=f,
                )
            )

        except (TypeError, ValueError):
            continue

    return readings


async def fetch_bou_readings(
    start: datetime,
    end: datetime,
    *,
    timeout_s: float = 30.0,
) -> list[GeomagneticReading]:
    """Fetch BOU definitive 1-minute XYZF observations from BGS HAPI."""
    start = normalize_timestamp(start)
    end = normalize_timestamp(end)

    params = {
        "id": BOU_DATASET_ID,
        "time.min": start.isoformat().replace("+00:00", "Z"),
        "time.max": end.isoformat().replace("+00:00", "Z"),
    }

    async with httpx.AsyncClient(timeout=timeout_s) as client:
        response = await client.get(
            f"{HAPI_BASE_URL}/data",
            params=params,
            headers={"Accept": "text/csv"},
        )

        response.raise_for_status()

        return parse_hapi_csv(response.text)


def reading_to_record(
    station_db_id: int,
    reading: GeomagneticReading,
) -> dict[str, Any]:
    """Convert a BOU reading into the database measurement record shape."""
    return {
        "station_id": station_db_id,
        "timestamp": reading.timestamp,
        "latitude": BOU_LATITUDE,
        "longitude": BOU_LONGITUDE,
        "magnetic_intensity_nt": reading.magnetic_intensity_nt,
        "magnetic_x_nt": reading.magnetic_x_nt,
        "magnetic_y_nt": reading.magnetic_y_nt,
        "magnetic_z_nt": reading.magnetic_z_nt,
        "magnetic_anomaly_nt": 0.0,
        "kp_index": None,
        "dst_index": None,
        "source": "INTERMAGNET-BGS",
        "is_fixture": False,
    }
