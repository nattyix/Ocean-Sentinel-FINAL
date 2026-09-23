"""Communication event and replay endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.dependencies import page_params
from app.db.session import get_db
from app.models.communication import CommunicationEvent
from app.schemas.common import Page, PageParams
from app.schemas.communication import CommunicationEventRead
from app.services.ingestion.comm_simulator import (
    CommSimulatorConfig,
    event_to_record,
    generate_comm_series,
)
from app.services.pipeline import run_communication_pipeline

router = APIRouter(prefix="/communication", tags=["communication"])


@router.get(
    "",
    response_model=Page[CommunicationEventRead],
    summary="List communication events",
)
def list_communication_events(
    params: PageParams = Depends(page_params),
    station_id: int | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    db: Session = Depends(get_db),
) -> Page[CommunicationEventRead]:
    """List stored communication events with optional filtering."""

    query = select(CommunicationEvent)

    if station_id is not None:
        query = query.where(CommunicationEvent.station_id == station_id)

    if start is not None:
        query = query.where(CommunicationEvent.timestamp >= start)

    if end is not None:
        query = query.where(CommunicationEvent.timestamp <= end)

    total = db.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    rows = db.scalars(
        query
        .order_by(
            CommunicationEvent.timestamp.desc(),
            CommunicationEvent.id.desc(),
        )
        .offset(params.offset)
        .limit(params.page_size)
    ).all()

    return Page(
        items=list(rows),
        total=total or 0,
        page=params.page,
        page_size=params.page_size,
    )


@router.post(
    "/replay",
    summary="Generate and ingest simulated communication events",
)
def replay_communication(
    count: int = 100,
    seed: int = 42,
    station_code: str = "COMM-REPLAY-01",
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """
    Generate a reproducible simulated communication sequence and
    ingest it through the existing communication pipeline.
    """

    if count <= 0:
        raise HTTPException(
            status_code=400,
            detail="count must be greater than zero.",
        )

    if count > 10000:
        raise HTTPException(
            status_code=400,
            detail="count must not exceed 10000.",
        )

    start = datetime.now(UTC).replace(microsecond=0)

    events = generate_comm_series(
        start=start,
        count=count,
        config=CommSimulatorConfig(),
        seed=seed,
    )

    raw_records = [
        event_to_record(
            station_db_id=0,
            event=event,
        )
        for event in events
    ]

    run = run_communication_pipeline(
        db,
        station_code=station_code,
        station_name="Communication Replay Station",
        latitude=0.0,
        longitude=0.0,
        raw_records=raw_records,
    )

    return {
        "status": "success",
        "station_code": station_code,
        "generated_count": count,
        "seed": seed,
        "start_timestamp": start,
        "end_timestamp": events[-1].timestamp if events else start,
    }