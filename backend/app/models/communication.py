"""Maritime communication event tables.

All rows are simulated (see app.services.ingestion.comm_simulator) — no
public dataset of real maritime comm traffic exists. `is_simulated` is
always True here, kept as an explicit column (rather than assumed)
so this table's provenance is self-documenting to anyone querying it
directly, matching the SDD's real-vs-simulated transparency principle.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.sensor import SensorMetadata


class CommunicationEvent(Base):
    __tablename__ = "communication_events"
    __table_args__ = (Index("ix_comm_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    latency_ms: Mapped[float] = mapped_column(Float)
    packet_loss_pct: Mapped[float] = mapped_column(Float)
    signal_strength_dbm: Mapped[float] = mapped_column(Float)
    satellite_link_up: Mapped[bool] = mapped_column(Boolean)
    dropout_duration_s: Mapped[float] = mapped_column(Float, default=0.0)

    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    injected_anomaly_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    station: Mapped["SensorMetadata"] = relationship(back_populates="communication_events")


class CommunicationFeature(Base):
    __tablename__ = "communication_features"
    __table_args__ = (Index("ix_comm_feature_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    reliability_score: Mapped[float] = mapped_column(Float)
    rolling_dropout_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    message_interval_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    message_interval_deviation_s: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )


    feature_version: Mapped[str] = mapped_column(String(16), default="v1")
