"""Aggregate dataset status and data-quality reporting across all pillars.

Backs GET /api/v1/datasets/status and GET /api/v1/health/data.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import DeclarativeBase, InstrumentedAttribute, Session

from app.models.communication import CommunicationEvent
from app.models.geomagnetic import GeomagneticMeasurement
from app.models.image import OceanImage
from app.models.wave import WaveMeasurement
from app.schemas.dataset import DatasetsStatus, DatasetSummary
from app.services.preprocessing.outliers import GEOMAGNETIC_PLAUSIBLE_RANGES, WAVE_PLAUSIBLE_RANGES
from app.services.preprocessing.quality import (
    QualityReport,
    build_report,
    check_no_duplicate_keys,
    check_non_empty,
    check_within_plausible_range,
)


def _summarize(
    db: Session,
    model: type[DeclarativeBase],
    pillar: str,
    timestamp_column: InstrumentedAttribute[datetime],
    station_id_column: InstrumentedAttribute[int],
    fixture_column: InstrumentedAttribute[bool] | None = None,
) -> DatasetSummary:
    """Row count, freshness, and station coverage for one pillar's table.

    Columns are passed explicitly (rather than accessed generically via
    `model.timestamp`) so this stays fully typed without relying on a
    structural Protocol matching SQLAlchemy's descriptor typing, which
    doesn't work cleanly here without the SQLAlchemy mypy plugin.
    """
    total = db.execute(select(func.count()).select_from(model)).scalar_one()

    fixture_count = 0
    if fixture_column is not None:
        fixture_count = db.execute(
            select(func.count()).select_from(model).where(fixture_column.is_(True))
        ).scalar_one()

    earliest, latest = db.execute(
        select(func.min(timestamp_column), func.max(timestamp_column))
    ).one()

    station_count = db.execute(
        select(func.count(func.distinct(station_id_column))).select_from(model)
    ).scalar_one()

    return DatasetSummary(
        pillar=pillar,
        row_count=total,
        fixture_row_count=fixture_count,
        earliest_timestamp=earliest,
        latest_timestamp=latest,
        station_count=station_count,
    )


def build_datasets_status(db: Session) -> DatasetsStatus:
    images_total = db.execute(select(func.count()).select_from(OceanImage)).scalar_one()
    images_augmented = db.execute(
        select(func.count()).select_from(OceanImage).where(OceanImage.is_augmented.is_(True))
    ).scalar_one()
    images_earliest, images_latest = db.execute(
        select(func.min(OceanImage.captured_at), func.max(OceanImage.captured_at))
    ).one()
    images_stations = db.execute(
        select(func.count(func.distinct(OceanImage.station_id))).select_from(OceanImage)
    ).scalar_one()

    return DatasetsStatus(
        wave=_summarize(
            db,
            WaveMeasurement,
            "wave",
            WaveMeasurement.timestamp,
            WaveMeasurement.station_id,
            fixture_column=WaveMeasurement.is_fixture,
        ),
        geomagnetic=_summarize(
            db,
            GeomagneticMeasurement,
            "geomagnetic",
            GeomagneticMeasurement.timestamp,
            GeomagneticMeasurement.station_id,
            fixture_column=GeomagneticMeasurement.is_fixture,
        ),
        communication=_summarize(
            db,
            CommunicationEvent,
            "communication",
            CommunicationEvent.timestamp,
            CommunicationEvent.station_id,
        ),
        images=DatasetSummary(
            pillar="images",
            row_count=images_total,
            fixture_row_count=images_augmented,
            earliest_timestamp=images_earliest,
            latest_timestamp=images_latest,
            station_count=images_stations,
        ),
        generated_at=datetime.now(UTC),
    )


def _rows_as_dicts(
    db: Session, model: type[DeclarativeBase], columns: tuple[str, ...]
) -> list[dict[str, Any]]:
    rows = db.execute(select(model)).scalars().all()
    return [{col: getattr(row, col) for col in columns} for row in rows]


def build_wave_quality_report(db: Session) -> QualityReport:
    records = _rows_as_dicts(
        db,
        WaveMeasurement,
        (
            "station_id",
            "timestamp",
            "wave_height_m",
            "dominant_wave_period_s",
            "wind_speed_mps",
            "water_temp_c",
            "air_temp_c",
            "atmospheric_pressure_hpa",
        ),
    )
    checks = [
        check_non_empty(records),
        check_no_duplicate_keys(records),
        check_within_plausible_range(records, WAVE_PLAUSIBLE_RANGES),
    ]
    return build_report("wave", checks)


def build_geomagnetic_quality_report(db: Session) -> QualityReport:
    records = _rows_as_dicts(
        db,
        GeomagneticMeasurement,
        ("station_id", "timestamp", "latitude", "longitude", "magnetic_intensity_nt", "kp_index"),
    )
    checks = [
        check_non_empty(records),
        check_no_duplicate_keys(
            records, key_fields=("station_id", "timestamp", "latitude", "longitude")
        ),
        check_within_plausible_range(records, GEOMAGNETIC_PLAUSIBLE_RANGES),
    ]
    return build_report("geomagnetic", checks)
