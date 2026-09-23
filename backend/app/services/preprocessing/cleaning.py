"""Missing-value handling and duplicate removal for tabular sensor readings.

Operates on lists of dicts (not DataFrames) — the volumes here (buoy/
geomagnetic readings) don't need pandas, and keeping this dependency-free
makes the functions trivial to unit test.
"""

from collections.abc import Iterable
from typing import Any

Record = dict[str, Any]


def drop_duplicate_records(
    records: Iterable[Record], key_fields: tuple[str, ...] = ("station_id", "timestamp")
) -> list[Record]:
    """Remove records with a duplicate (station_id, timestamp) key, keeping the first occurrence."""
    seen: set[tuple[Any, ...]] = set()
    deduped: list[Record] = []
    for record in records:
        key = tuple(record.get(field) for field in key_fields)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(record)
    return deduped


def fill_missing_numeric(
    records: Iterable[Record], fields: tuple[str, ...], strategy: str = "none"
) -> list[Record]:
    """Fill missing numeric fields.

    strategy="none": leave gaps as None (NDBC uses 99.0/999.0 sentinels for
    "missing" — those must already be converted to None upstream, e.g. via
    `normalize_ndbc_sentinels`, before this runs).
    strategy="forward_fill": carry the last non-null value forward, per field,
    in record order — appropriate for slowly-varying readings like
    atmospheric pressure, not for anomaly-sensitive fields like wave height.
    """
    if strategy not in {"none", "forward_fill"}:
        raise ValueError(f"Unknown fill strategy: {strategy}")

    records = list(records)
    if strategy == "none":
        return records

    last_seen: dict[str, Any] = {}
    filled: list[Record] = []
    for record in records:
        new_record = dict(record)
        for field in fields:
            value = new_record.get(field)
            if value is None and field in last_seen:
                new_record[field] = last_seen[field]
            elif value is not None:
                last_seen[field] = value
        filled.append(new_record)
    return filled


def normalize_ndbc_sentinels(records: Iterable[Record], fields: tuple[str, ...]) -> list[Record]:
    """Convert NDBC's missing-value sentinels (99.0, 999.0, 9999.0, MM) to None."""
    sentinels = {99.0, 999.0, 9999.0, "MM"}
    normalized: list[Record] = []
    for record in records:
        new_record = dict(record)
        for field in fields:
            if new_record.get(field) in sentinels:
                new_record[field] = None
        normalized.append(new_record)
    return normalized
