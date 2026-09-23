"""Outlier detection/handling for raw sensor readings.

Deliberately simple statistical checks here (Sprint 2 = data engineering,
not modeling) — this flags implausible values for the quality report and
optionally nulls them out; it does not attempt anomaly detection, which
belongs to the AI pipeline in later sprints.
"""

from dataclasses import dataclass
from typing import Any

Record = dict[str, Any]


@dataclass(frozen=True)
class PlausibleRange:
    field: str
    minimum: float
    maximum: float


# Physically plausible ranges used to catch sensor glitches, not statistical
# anomalies — e.g. a wave height of 500m is a data error, not a rogue wave.
WAVE_PLAUSIBLE_RANGES: tuple[PlausibleRange, ...] = (
    PlausibleRange("wave_height_m", 0.0, 30.0),
    PlausibleRange("dominant_wave_period_s", 0.0, 30.0),
    PlausibleRange("wind_speed_mps", 0.0, 100.0),
    PlausibleRange("water_temp_c", -5.0, 40.0),
    PlausibleRange("air_temp_c", -60.0, 60.0),
    PlausibleRange("atmospheric_pressure_hpa", 850.0, 1085.0),
)

GEOMAGNETIC_PLAUSIBLE_RANGES: tuple[PlausibleRange, ...] = (
    PlausibleRange("magnetic_intensity_nt", 20_000.0, 70_000.0),
    PlausibleRange("kp_index", 0.0, 9.0),
)


def flag_out_of_range(records: list[Record], ranges: tuple[PlausibleRange, ...]) -> list[Record]:
    """Return only the records that violate at least one plausible range."""
    flagged: list[Record] = []
    for record in records:
        for r in ranges:
            value = record.get(r.field)
            if value is not None and not (r.minimum <= value <= r.maximum):
                flagged.append(record)
                break
    return flagged


def null_out_of_range(records: list[Record], ranges: tuple[PlausibleRange, ...]) -> list[Record]:
    """Return a copy of records with out-of-range fields set to None instead of dropping the row."""
    cleaned: list[Record] = []
    for record in records:
        new_record = dict(record)
        for r in ranges:
            value = new_record.get(r.field)
            if value is not None and not (r.minimum <= value <= r.maximum):
                new_record[r.field] = None
        cleaned.append(new_record)
    return cleaned
