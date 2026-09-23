"""Geomagnetic measurement endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.dependencies import page_params
from app.db.session import get_db
from app.models.geomagnetic import GeomagneticMeasurement
from app.schemas.common import Page, PageParams
from app.schemas.geomagnetic import GeomagneticMeasurementRead

router = APIRouter(prefix="/geomagnetic", tags=["geomagnetic"])


@router.get(
    "", response_model=Page[GeomagneticMeasurementRead], summary="List geomagnetic readings"
)
def list_geomagnetic_measurements(
    params: PageParams = Depends(page_params),
    station_id: int | None = None,
    db: Session = Depends(get_db),
) -> Page[GeomagneticMeasurementRead]:
    query = select(GeomagneticMeasurement)
    if station_id is not None:
        query = query.where(GeomagneticMeasurement.station_id == station_id)
    if params.start is not None:
        query = query.where(GeomagneticMeasurement.timestamp >= params.start)
    if params.end is not None:
        query = query.where(GeomagneticMeasurement.timestamp <= params.end)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = (
        db.execute(
            query.order_by(GeomagneticMeasurement.timestamp.desc())
            .offset(params.offset)
            .limit(params.page_size)
        )
        .scalars()
        .all()
    )

    return Page[GeomagneticMeasurementRead](
        items=[GeomagneticMeasurementRead.model_validate(r) for r in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )
