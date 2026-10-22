"""Application-level risk alert persistence.

Stores software alerts generated from real Fusion Engine results.

This model is intentionally separate from ``hardware_commands``:
- ``alerts`` stores the application/dashboard alert event.
- ``hardware_commands`` stores the physical actuator command sent to the
  vessel prototype.

An alert is therefore evidence of a Fusion risk condition, not a hardware
command itself.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AlertRecord(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
    )

    alert_level: Mapped[str] = mapped_column(
        String(16),
        index=True,
    )

    risk_tier: Mapped[str] = mapped_column(
        String(16),
        index=True,
    )

    risk_score: Mapped[float] = mapped_column(Float)

    confidence: Mapped[float] = mapped_column(Float)

    title: Mapped[str] = mapped_column(String(128))

    message: Mapped[str] = mapped_column(String(512))

    affected_modules: Mapped[list[Any]] = mapped_column(JSON)

    evidence: Mapped[list[Any]] = mapped_column(JSON)

    consistency: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
