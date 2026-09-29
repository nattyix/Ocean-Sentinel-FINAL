"""Read-only Sentinel Log endpoint."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.sentinel_log import EventSeverity, EventType, SentinelLogResponse
from app.services.sentinel_log import get_sentinel_log

router = APIRouter(prefix="/sentinel-log", tags=["sentinel-log"])


@router.get("", response_model=SentinelLogResponse, response_model_by_alias=True)
def read_sentinel_log(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=500)] = 150,
    start: datetime | None = None,
    end: datetime | None = None,
    device_id: str | None = None,
    event_type: EventType | None = None,
    severity: EventSeverity | None = None,
    source: str | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    include_telemetry: bool = False,
) -> SentinelLogResponse:
    return get_sentinel_log(
        db,
        limit=limit,
        start=start,
        end=end,
        device_id=device_id,
        event_type=event_type,
        severity=severity,
        source=source,
        search=search,
        include_telemetry=include_telemetry,
    )
