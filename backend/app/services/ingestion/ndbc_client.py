"""NOAA National Data Buoy Center (NDBC) ingestion client.

Real HTTP client for NDBC's `realtime2` text feeds
(https://www.ndbc.noaa.gov/data/realtime2/{station}.txt), which is the
standard, no-auth-required, public source for buoy readings.

Not exercised against the live network in this sprint's automated tests
or CI (NDBC isn't reachable from a sandboxed/offline environment) —
`parse_ndbc_text` is unit-tested directly against a captured sample
format, and `fetch_station_readings` is exercised manually against the
real endpoint during development. Requires outbound network access to
ndbc.noaa.gov to run for real.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

NDBC_REALTIME_URL_TEMPLATE = "https://www.ndbc.noaa.gov/data/realtime2/{station_id}.txt"

_MISSING_SENTINELS = {"MM", "99.0", "999.0", "9999.0", "99.00", "999.00"}


@dataclass(frozen=True)
class NdbcReading:
    """One parsed row from an NDBC realtime2 feed, in raw NDBC units."""

    timestamp: datetime
    wave_height_m: float | None
    dominant_wave_period_s: float | None
    wind_speed_mps: float | None
    wind_direction_deg: float | None
    water_temp_c: float | None
    air_temp_c: float | None
    atmospheric_pressure_hpa: float | None


def _parse_field(value: str) -> float | None:
    return None if value in _MISSING_SENTINELS else float(value)


def parse_ndbc_text(raw_text: str) -> list[NdbcReading]:
    """Parse the raw realtime2/historical `.txt` body into structured readings.

    The feed has two header lines — column names (prefixed with `#`), then
    units — followed by one row per observation, whitespace-delimited.
    Column names are read from the real header rather than assumed as a
    fixed list: NDBC's column set genuinely varies by station and year
    (e.g. some historical files omit `PTDY`, the pressure-tendency column) —
    discovered against real downloaded data, where a hardcoded 19-column
    assumption silently parsed zero rows from an 18-column file.
    """
    lines = [line for line in raw_text.strip().splitlines() if line.strip()]
    if len(lines) < 3:
        return []

    header_line = lines[0].lstrip("#").split()
    data_lines = lines[2:]  # skip the two header rows (column names, then units)
    readings: list[NdbcReading] = []

    for line in data_lines:
        fields = line.split()
        if len(fields) < len(header_line):
            continue
        row: dict[str, str] = dict(zip(header_line, fields, strict=False))

        try:
            timestamp = datetime(
                int(row["YY"]),
                int(row["MM"]),
                int(row["DD"]),
                int(row["hh"]),
                int(row["mm"]),
                tzinfo=UTC,
            )
        except (KeyError, ValueError):
            continue

        readings.append(
            NdbcReading(
                timestamp=timestamp,
                wave_height_m=_parse_field(row.get("WVHT", "MM")),
                dominant_wave_period_s=_parse_field(row.get("DPD", "MM")),
                wind_speed_mps=_parse_field(row.get("WSPD", "MM")),
                wind_direction_deg=_parse_field(row.get("WDIR", "MM")),
                water_temp_c=_parse_field(row.get("WTMP", "MM")),
                air_temp_c=_parse_field(row.get("ATMP", "MM")),
                atmospheric_pressure_hpa=_parse_field(row.get("PRES", "MM")),
            )
        )

    return readings


async def fetch_station_readings(station_id: str, *, timeout_s: float = 10.0) -> list[NdbcReading]:
    """Fetch and parse the latest realtime2 readings for one NDBC station.

    Raises httpx.HTTPStatusError on a non-2xx response (e.g. an unknown
    station ID) and httpx.RequestError on network failure — callers should
    catch both and route through the pipeline's error logging rather than
    letting an ingestion failure crash the whole run (see
    app.services.monitoring.pipeline_logger).
    """
    url = NDBC_REALTIME_URL_TEMPLATE.format(station_id=station_id)
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        response = await client.get(url)
        response.raise_for_status()
        return parse_ndbc_text(response.text)


def reading_to_record(station_db_id: int, reading: NdbcReading) -> dict[str, Any]:
    """Convert a parsed NdbcReading into the dict shape the preprocessing/storage layer expects."""
    return {
        "station_id": station_db_id,
        "timestamp": reading.timestamp,
        "wave_height_m": reading.wave_height_m,
        "dominant_wave_period_s": reading.dominant_wave_period_s,
        "wind_speed_mps": reading.wind_speed_mps,
        "wind_direction_deg": reading.wind_direction_deg,
        "water_temp_c": reading.water_temp_c,
        "air_temp_c": reading.air_temp_c,
        "atmospheric_pressure_hpa": reading.atmospheric_pressure_hpa,
        "current_speed_mps": None,  # not present in the standard meteorological feed
        "source": "NOAA-NDBC",
        "is_fixture": False,
    }
