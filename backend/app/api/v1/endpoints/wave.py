"""Wave measurement endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.dependencies import page_params
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.wave import WaveMeasurement
from app.schemas.common import Page, PageParams
from app.schemas.wave import WaveMeasurementRead

router = APIRouter(prefix="/wave", tags=["wave"])


@router.get("", response_model=Page[WaveMeasurementRead], summary="List wave measurements")
def list_wave_measurements(
    params: PageParams = Depends(page_params),
    station_id: int | None = None,
    db: Session = Depends(get_db),
) -> Page[WaveMeasurementRead]:
    query = select(WaveMeasurement)
    if station_id is not None:
        query = query.where(WaveMeasurement.station_id == station_id)
    if params.start is not None:
        query = query.where(WaveMeasurement.timestamp >= params.start)
    if params.end is not None:
        query = query.where(WaveMeasurement.timestamp <= params.end)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = (
        db.execute(
            query.order_by(WaveMeasurement.timestamp.desc())
            .offset(params.offset)
            .limit(params.page_size)
        )
        .scalars()
        .all()
    )

    return Page[WaveMeasurementRead](
        items=[WaveMeasurementRead.model_validate(r) for r in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get(
    "/latest", response_model=list[WaveMeasurementRead], summary="Latest reading per station"
)
def get_latest_wave_measurements(
    station_id: int | None = None, db: Session = Depends(get_db)
) -> list[WaveMeasurementRead]:
    latest_per_station = select(
        WaveMeasurement.station_id,
        func.max(WaveMeasurement.timestamp).label("max_ts"),
    ).group_by(WaveMeasurement.station_id)
    if station_id is not None:
        latest_per_station = latest_per_station.where(WaveMeasurement.station_id == station_id)
    latest_subq = latest_per_station.subquery()

    rows = (
        db.execute(
            select(WaveMeasurement).join(
                latest_subq,
                (WaveMeasurement.station_id == latest_subq.c.station_id)
                & (WaveMeasurement.timestamp == latest_subq.c.max_ts),
            )
        )
        .scalars()
        .all()
    )

    if station_id is not None and not rows:
        raise NotFoundError(f"No wave measurements found for station_id={station_id}")

    return [WaveMeasurementRead.model_validate(r) for r in rows]


@router.get(
    "/history", response_model=Page[WaveMeasurementRead], summary="Full history for one station"
)
def get_wave_history(
    station_id: int,
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[WaveMeasurementRead]:
    query = select(WaveMeasurement).where(WaveMeasurement.station_id == station_id)
    if params.start is not None:
        query = query.where(WaveMeasurement.timestamp >= params.start)
    if params.end is not None:
        query = query.where(WaveMeasurement.timestamp <= params.end)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = (
        db.execute(
            query.order_by(WaveMeasurement.timestamp.asc())
            .offset(params.offset)
            .limit(params.page_size)
        )
        .scalars()
        .all()
    )

    return Page[WaveMeasurementRead](
        items=[WaveMeasurementRead.model_validate(r) for r in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )
