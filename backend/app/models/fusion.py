"""Fusion result persistence.

Every POST /fusion/predict call is logged here — this is what backs
GET /fusion/history and /fusion/latest. Kept as one denormalized JSON-ish
row rather than a fully normalized schema (separate tables per
recommendation, per contributing factor, etc.) since fusion results are
read as a whole unit (never queried by individual recommendation text,
for example) — normalizing further would add join complexity with no
real query benefit.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FusionResultRecord(Base):
    __tablename__ = "fusion_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    overall_risk: Mapped[str] = mapped_column(String(16))
    overall_confidence: Mapped[float] = mapped_column(Float)
    risk_score: Mapped[float] = mapped_column(Float)
    risk_trend: Mapped[str] = mapped_column(String(16))
    fusion_strategy: Mapped[str] = mapped_column(String(64))
    fusion_latency_ms: Mapped[float] = mapped_column(Float)

    contributing_factors: Mapped[dict[str, Any]] = mapped_column(JSON)
    reasoning: Mapped[list[Any]] = mapped_column(JSON)
    recommendations: Mapped[list[Any]] = mapped_column(JSON)
    affected_modules: Mapped[list[Any]] = mapped_column(JSON)
    module_details: Mapped[list[Any]] = mapped_column(JSON)
    risk_timeline: Mapped[list[Any]] = mapped_column(JSON)
    # Cross-modal consistency diagnostic, stored as the serialized
    # FusionConsistency dict. Present with a default so rows written by older
    # code paths (which predate the consistency contract) still load.
    consistency: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # Set only for runs produced by the telemetry-triggered worker, naming the
    # hardware_telemetry row that caused them. The unique constraint is what
    # makes a worker restart, a second worker process, or a re-poll unable to
    # write a duplicate record for the same packet.
    source_telemetry_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, unique=True, index=True
    )
