"""Software risk-alert API endpoints.

These endpoints expose application-level alerts generated from Fusion
results. They are separate from the physical hardware command API.
"""

from __future__ import annotations

from typing import Literal, cast

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.alert import AlertRecord
from app.schemas.alert import AlertAcknowledgeResponse, AlertResponse
from app.services.fusion import alert as alert_service

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _to_response(record: AlertRecord) -> AlertResponse:
    return AlertResponse(
        id=record.id,
        created_at=record.created_at,
        alert_level=cast(Literal["info", "advisory", "urgent"], record.alert_level),
        risk_tier=record.risk_tier,
        risk_score=record.risk_score,
        confidence=record.confidence,
        title=record.title,
        message=record.message,
        affected_modules=record.affected_modules,
        evidence=record.evidence,
        consistency=record.consistency,
        acknowledged_at=record.acknowledged_at,
    )


@router.get(
    "",
    response_model=list[AlertResponse],
    summary="Recent software risk alerts",
)
def get_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    records = alert_service.get_alert_history(db, limit=limit)
    return [_to_response(record) for record in records]


@router.get(
    "/latest",
    response_model=AlertResponse,
    summary="Most recent software risk alert",
)
def get_latest_alert(
    db: Session = Depends(get_db),
) -> AlertResponse:
    record = alert_service.get_latest_alert(db)

    if record is None:
        raise NotFoundError("No software alerts have been generated yet.")

    return _to_response(record)


@router.get(
    "/{alert_id}",
    response_model=AlertResponse,
    summary="Get one software risk alert",
)
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
) -> AlertResponse:
    record = alert_service.get_alert(db, alert_id)

    if record is None:
        raise NotFoundError(f"No software alert with id {alert_id}.")

    return _to_response(record)


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertAcknowledgeResponse,
    summary="Acknowledge a software risk alert",
)
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
) -> AlertAcknowledgeResponse:
    record = alert_service.acknowledge_alert(db, alert_id)

    if record is None:
        raise NotFoundError(f"No software alert with id {alert_id}.")

    return AlertAcknowledgeResponse(
        id=record.id,
        acknowledged_at=record.acknowledged_at,
    )
