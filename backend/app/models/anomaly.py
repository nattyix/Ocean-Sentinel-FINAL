"""Anomaly event and prediction history tables.

Sprint 2 does not run any model, so these tables exist as the schema
target for Sprint 3+ — kept here now so the API/frontend contracts
(GET /datasets/status, the data quality dashboard) can be built
against a stable shape from the start rather than changing later.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.sensor import SensorMetadata


class Pillar(StrEnum):
    WAVE = "wave"
    GEOMAGNETIC = "geomagnetic"
    COMMUNICATION = "communication"
    SEASTATE = "seastate"


class AnomalyEvent(Base):
    """Ground-truth / evaluation-only anomaly log — never read at inference.

    Holds both real events (Draupner-criterion rogue waves, NOAA storm
    catalogue entries) and simulated injected comm anomalies, each
    tagged via `source`. See SDD §9, `evaluation_ground_truth`.
    """

    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    pillar: Mapped[Pillar] = mapped_column(Enum(Pillar))
    event_type: Mapped[str] = mapped_column(String(64))
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(16))  # "real" | "simulated"

    station: Mapped["SensorMetadata"] = relationship(back_populates="anomaly_events")


class PredictionHistory(Base):
    """Fused risk index snapshots — populated starting Sprint 3+ once models exist."""

    __tablename__ = "prediction_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    wave_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    geomagnetic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    communication_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    seastate_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    fused_risk_index: Mapped[float | None] = mapped_column(Float, nullable=True)

    model_version: Mapped[str] = mapped_column(String(16), default="unset")
