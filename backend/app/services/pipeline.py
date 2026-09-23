"""Per-pillar pipeline orchestration: ingest -> validate -> clean -> feature-engineer -> store.

Each `run_*_pipeline` function is intentionally decoupled from *how* raw
records were obtained (network fetch, local fixture, simulator) — callers
(CLI scripts, or a future scheduled job) fetch the raw data and pass it
in, so these functions stay testable without network/filesystem access.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.communication import CommunicationEvent, CommunicationFeature
from app.models.geomagnetic import GeomagneticFeature, GeomagneticMeasurement
from app.models.sensor import SensorType
from app.models.wave import WaveFeature, WaveMeasurement
from app.services.features.communication_features import compute_communication_features
from app.services.features.geomagnetic_features import compute_geomagnetic_features
from app.services.features.wave_features import compute_wave_features
from app.services.monitoring.pipeline_logger import PipelineRun
from app.services.preprocessing.cleaning import drop_duplicate_records, normalize_ndbc_sentinels
from app.services.preprocessing.outliers import (
    GEOMAGNETIC_PLAUSIBLE_RANGES,
    WAVE_PLAUSIBLE_RANGES,
    null_out_of_range,
)
from app.services.storage import bulk_insert, get_or_create_station

_WAVE_NUMERIC_FIELDS = (
    "wave_height_m",
    "dominant_wave_period_s",
    "wind_speed_mps",
    "wind_direction_deg",
    "water_temp_c",
    "air_temp_c",
    "atmospheric_pressure_hpa",
)


def run_wave_pipeline(
    db: Session,
    *,
    station_code: str,
    station_name: str,
    latitude: float,
    longitude: float,
    raw_records: list[dict[str, Any]],
) -> PipelineRun:
    """Ingest, clean, feature-engineer, and store a batch of wave readings for one station."""
    run = PipelineRun(pillar="wave")

    station = get_or_create_station(
        db,
        station_code=station_code,
        name=station_name,
        sensor_type=SensorType.BUOY,
        latitude=latitude,
        longitude=longitude,
        source=raw_records[0]["source"] if raw_records else "NOAA-NDBC",
    )

    with run.step("normalize_sentinels", records_in=len(raw_records)) as out:
        normalized = normalize_ndbc_sentinels(raw_records, _WAVE_NUMERIC_FIELDS)
        out["records_out"] = len(normalized)

    with run.step("deduplicate", records_in=len(normalized)) as out:
        deduped = drop_duplicate_records(normalized)
        out["records_out"] = len(deduped)

    with run.step("handle_outliers", records_in=len(deduped)) as out:
        cleaned = null_out_of_range(deduped, WAVE_PLAUSIBLE_RANGES)
        out["records_out"] = len(cleaned)

    for record in cleaned:
        record["station_id"] = station.id

    with run.step("store_raw", records_in=len(cleaned)) as out:
        inserted = bulk_insert(db, WaveMeasurement, cleaned)
        out["records_out"] = inserted

    with run.step("engineer_features", records_in=len(cleaned)) as out:
        ordered = sorted(cleaned, key=lambda r: r["timestamp"])
        timestamps: list[datetime] = [r["timestamp"] for r in ordered]
        features = compute_wave_features(
            timestamps=timestamps,
            wave_height_m=[r["wave_height_m"] for r in ordered],
            dominant_period_s=[r["dominant_wave_period_s"] for r in ordered],
            atmospheric_pressure_hpa=[r["atmospheric_pressure_hpa"] for r in ordered],
            wind_speed_mps=[r["wind_speed_mps"] for r in ordered],
        )
        feature_records = [
            {"station_id": station.id, "timestamp": ts, "feature_version": "v1", **feat}
            for ts, feat in zip(timestamps, features, strict=True)
        ]
        inserted = bulk_insert(db, WaveFeature, feature_records)
        out["records_out"] = inserted

    db.commit()
    return run


def run_geomagnetic_pipeline(
    db: Session,
    *,
    station_code: str,
    station_name: str,
    latitude: float,
    longitude: float,
    raw_records: list[dict[str, Any]],
) -> PipelineRun:
    """Ingest, clean, feature-engineer, and store a batch of geomagnetic readings for a station."""
    run = PipelineRun(pillar="geomagnetic")

    station = get_or_create_station(
        db,
        station_code=station_code,
        name=station_name,
        sensor_type=SensorType.GEOMAGNETIC,
        latitude=latitude,
        longitude=longitude,
        source=raw_records[0]["source"] if raw_records else "EMAG2",
    )

    with run.step("deduplicate", records_in=len(raw_records)) as out:
        deduped = drop_duplicate_records(
            raw_records, key_fields=("station_id", "timestamp", "latitude", "longitude")
        )
        out["records_out"] = len(deduped)

    with run.step("handle_outliers", records_in=len(deduped)) as out:
        cleaned = null_out_of_range(deduped, GEOMAGNETIC_PLAUSIBLE_RANGES)
        out["records_out"] = len(cleaned)

    for record in cleaned:
        record["station_id"] = station.id

    with run.step("store_raw", records_in=len(cleaned)) as out:
        inserted = bulk_insert(db, GeomagneticMeasurement, cleaned)
        out["records_out"] = inserted

    with run.step("engineer_features", records_in=len(cleaned)) as out:
        ordered = sorted(cleaned, key=lambda r: r["timestamp"])
        timestamps = [r["timestamp"] for r in ordered]
        features = compute_geomagnetic_features(
            timestamps=timestamps,
            magnetic_intensity_nt=[r["magnetic_intensity_nt"] for r in ordered],
            kp_index=[r["kp_index"] for r in ordered],
        )
        feature_records = [
            {"station_id": station.id, "timestamp": ts, "feature_version": "v1", **feat}
            for ts, feat in zip(timestamps, features, strict=True)
        ]
        inserted = bulk_insert(db, GeomagneticFeature, feature_records)
        out["records_out"] = inserted

    db.commit()
    return run


def run_communication_pipeline(
    db: Session,
    *,
    station_code: str,
    station_name: str,
    latitude: float,
    longitude: float,
    raw_records: list[dict[str, Any]],
) -> PipelineRun:
    """Store a batch of simulated communication events and engineer reliability features."""
    run = PipelineRun(pillar="communication")

    station = get_or_create_station(
        db,
        station_code=station_code,
        name=station_name,
        sensor_type=SensorType.COMM_RELAY,
        latitude=latitude,
        longitude=longitude,
        source="simulated",
    )

    with run.step("deduplicate", records_in=len(raw_records)) as out:
        deduped = drop_duplicate_records(raw_records)
        out["records_out"] = len(deduped)

    for record in deduped:
        record["station_id"] = station.id

    with run.step("store_raw", records_in=len(deduped)) as out:
        inserted = bulk_insert(db, CommunicationEvent, deduped)
        out["records_out"] = inserted

    with run.step("engineer_features", records_in=len(deduped)) as out:
        ordered = sorted(deduped, key=lambda r: r["timestamp"])
        timestamps = [r["timestamp"] for r in ordered]
        features = compute_communication_features(
            packet_loss_pct=[r["packet_loss_pct"] for r in ordered],
            latency_ms=[r["latency_ms"] for r in ordered],
            satellite_link_up=[r["satellite_link_up"] for r in ordered],
            timestamps=timestamps,
        )
        feature_records = [
            {"station_id": station.id, "timestamp": ts, "feature_version": "v1", **feat}
            for ts, feat in zip(timestamps, features, strict=True)
        ]
        inserted = bulk_insert(db, CommunicationFeature, feature_records)
        out["records_out"] = inserted

    db.commit()
    return run
