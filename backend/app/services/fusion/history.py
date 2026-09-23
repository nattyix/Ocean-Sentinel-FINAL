"""Persists and reads FusionResultRecord rows — backs GET /fusion/history
and GET /fusion/latest.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fusion import FusionResultRecord
from app.schemas.fusion import FusionResult


def log_fusion_result(
    db: Session,
    result: FusionResult,
) -> FusionResultRecord:
    record = FusionResultRecord(
        prediction_timestamp=result.prediction_timestamp,
        overall_risk=result.overall_risk.value,
        overall_confidence=result.overall_confidence,
        risk_score=result.risk_score,
        risk_trend=result.risk_trend,
        fusion_strategy=result.fusion_strategy,
        fusion_latency_ms=result.fusion_latency_ms,
        contributing_factors=result.contributing_factors,
        reasoning=result.reasoning,
        recommendations=[r.model_dump() for r in result.recommendations],
        affected_modules=[m.value for m in result.affected_modules],
        module_details=[m.model_dump() for m in result.module_details],
        consistency=result.consistency.model_dump(),
        risk_timeline=[p.model_dump() for p in result.risk_timeline],
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


def get_history(
    db: Session,
    limit: int = 50,
) -> list[FusionResultRecord]:
    return list(
        db.execute(
            select(FusionResultRecord)
            .order_by(FusionResultRecord.prediction_timestamp.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_latest(
    db: Session,
) -> FusionResultRecord | None:
    return db.execute(
        select(FusionResultRecord)
        .order_by(FusionResultRecord.prediction_timestamp.desc())
        .limit(1)
    ).scalar_one_or_none()