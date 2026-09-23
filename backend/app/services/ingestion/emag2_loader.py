"""EMAG2 geomagnetic anomaly grid loader.

Unlike NDBC, EMAG2 (Earth Magnetic Anomaly Grid 2) is not a live API —
NOAA/NCEI distributes it as a static global grid file (CSV or NetCDF),
downloaded once and re-used. This loader reads a local CSV extract with
columns (latitude, longitude, magnetic_anomaly_nt); the actual grid file
is not fetched over the network here (EMAG2 hosting isn't reachable from
this sandbox) — download it manually from NOAA/NCEI and point
`load_emag2_csv` at the extracted file.

`magnetic_intensity_nt` (as opposed to the anomaly) additionally requires
a reference field (e.g. IGRF) subtracted from/added to the anomaly grid;
Sprint 2 stores the anomaly value directly and derives a placeholder
intensity from it (documented in `_estimate_intensity`) — a real IGRF
reference model is a Sprint 3 addition once the geomagnetic model needs
physically accurate intensity, not just anomaly, values.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.services.preprocessing.normalization import normalize_coordinates

# Rough mean-field reference used only to derive a plausible "intensity"
# value from the anomaly grid for Sprint 2's schema — see module docstring.
_REFERENCE_FIELD_NT = 50_000.0


@dataclass(frozen=True)
class Emag2GridPoint:
    latitude: float
    longitude: float
    magnetic_anomaly_nt: float


def load_emag2_csv(path: Path) -> list[Emag2GridPoint]:
    """Parse a local EMAG2 CSV extract with (latitude, longitude, magnetic_anomaly_nt) columns."""
    points: list[Emag2GridPoint] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            lat, lon = normalize_coordinates(float(row["latitude"]), float(row["longitude"]))
            points.append(
                Emag2GridPoint(
                    latitude=lat,
                    longitude=lon,
                    magnetic_anomaly_nt=float(row["magnetic_anomaly_nt"]),
                )
            )
    return points


def _estimate_intensity(anomaly_nt: float) -> float:
    return _REFERENCE_FIELD_NT + anomaly_nt


def grid_point_to_record(
    station_db_id: int, point: Emag2GridPoint, observed_at: datetime | None = None
) -> dict[str, Any]:
    """Convert a parsed grid point into the dict shape the storage layer expects.

    EMAG2 is a static grid, not a timeseries, so `observed_at` defaults to
    the load time — each ingestion run effectively re-samples the same
    static field at "now", which is intentional (the anomaly value itself
    doesn't change; only our sampling timestamp does) until this is
    combined with a genuinely time-varying source like NOAA SWPC's Kp/Dst
    indices in Sprint 3.
    """
    return {
        "station_id": station_db_id,
        "timestamp": observed_at or datetime.now(UTC),
        "latitude": point.latitude,
        "longitude": point.longitude,
        "magnetic_intensity_nt": _estimate_intensity(point.magnetic_anomaly_nt),
        "magnetic_anomaly_nt": point.magnetic_anomaly_nt,
        "kp_index": None,
        "dst_index": None,
        "source": "EMAG2",
        "is_fixture": False,
    }
