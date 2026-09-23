"""Software alert generation from Fusion Engine results.

This service creates application-level alerts for the dashboard and alert
history. It is deliberately separate from the physical hardware alerting
system.

Hardware commands, ESP32 communication, LED logic, and buzzer logic are not
handled here.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alert import AlertRecord
from app.schemas.fusion import FusionResult


def _alert_level(result: FusionResult) -> str | None:
    """Map the Fusion risk tier to an actionable software alert level.

    SAFE and LOW do not create software alerts. MODERATE creates an advisory
    alert, while HIGH and CRITICAL create urgent alerts.
    """
    risk = result.overall_risk.value

    if risk == "MODERATE":
        return "advisory"

    if risk in {"HIGH", "CRITICAL"}:
        return "urgent"

    return None


def _title(alert_level: str, risk_tier: str) -> str:
    if alert_level == "urgent":
        return f"{risk_tier} maritime risk detected"

    return f"{risk_tier} maritime risk advisory"


def _message(result: FusionResult, alert_level: str) -> str:
    risk = result.overall_risk.value
    score = result.risk_score
    confidence = result.overall_confidence

    if alert_level == "urgent":
        prefix = f"Fusion Engine reports {risk} maritime risk."
    else:
        prefix = f"Fusion Engine reports {risk} maritime risk requiring attention."

    return (
        f"{prefix} Risk score {score:.2f} with "
        f"{confidence:.0%} overall confidence."
    )


def _evidence(result: FusionResult) -> list[str]:
    """Collect concise evidence from the actual Fusion result."""
    evidence: list[str] = []

    for contribution in result.module_details:
        if not contribution.available:
            continue

        if contribution.raw_summary:
            evidence.append(
                f"{contribution.module.value}: {contribution.raw_summary}"
            )

    for recommendation in result.recommendations:
        if recommendation.priority in {"advisory", "urgent"}:
            evidence.append(
                f"Recommendation: {recommendation.action}"
            )

    if result.consistency.consistency_level != "INSUFFICIENT_DATA":
        evidence.append(
            "Cross-modal consistency: "
            f"{result.consistency.consistency_level.lower()} "
            f"({result.consistency.consistency_score:.2f})."
        )

    return evidence


def _same_active_alert_exists(
    db: Session,
    *,
    alert_level: str,
    risk_tier: str,
) -> bool:
    """Prevent repeated identical active alerts from automatic cycles.

    An acknowledged alert is not considered active, so a later occurrence
    can create a new alert.
    """
    record = db.execute(
        select(AlertRecord)
        .where(
            AlertRecord.alert_level == alert_level,
            AlertRecord.risk_tier == risk_tier,
            AlertRecord.acknowledged_at.is_(None),
        )
        .order_by(AlertRecord.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    return record is not None


def create_alert_from_fusion(
    db: Session,
    result: FusionResult,
) -> AlertRecord | None:
    """Create an actionable software alert from a Fusion result.

    Returns ``None`` for SAFE/LOW results or when an identical active alert
    already exists.

    This function does not interact with the hardware subsystem.
    """
    alert_level = _alert_level(result)

    if alert_level is None:
        return None

    risk_tier = result.overall_risk.value

    if _same_active_alert_exists(
        db,
        alert_level=alert_level,
        risk_tier=risk_tier,
    ):
        return None

    record = AlertRecord(
        created_at=datetime.now(UTC),
        alert_level=alert_level,
        risk_tier=risk_tier,
        risk_score=result.risk_score,
        confidence=result.overall_confidence,
        title=_title(alert_level, risk_tier),
        message=_message(result, alert_level),
        affected_modules=[
            module.value for module in result.affected_modules
        ],
        evidence=_evidence(result),
        consistency=result.consistency.model_dump(),
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


def get_alert_history(
    db: Session,
    *,
    limit: int = 50,
) -> list[AlertRecord]:
    """Return recent software alerts, newest first."""
    return list(
        db.execute(
            select(AlertRecord)
            .order_by(AlertRecord.created_at.desc(), AlertRecord.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_latest_alert(
    db: Session,
) -> AlertRecord | None:
    """Return the most recent software alert."""
    return db.execute(
        select(AlertRecord)
        .order_by(AlertRecord.created_at.desc(), AlertRecord.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def get_alert(
    db: Session,
    alert_id: int,
) -> AlertRecord | None:
    """Return one software alert by ID."""
    return db.execute(
        select(AlertRecord)
        .where(AlertRecord.id == alert_id)
    ).scalar_one_or_none()


def acknowledge_alert(
    db: Session,
    alert_id: int,
) -> AlertRecord | None:
    """Acknowledge a software alert."""
    record = get_alert(db, alert_id)

    if record is None:
        return None

    if record.acknowledged_at is None:
        record.acknowledged_at = datetime.now(UTC)
        db.commit()
        db.refresh(record)

    return record
