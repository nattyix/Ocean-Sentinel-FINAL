"""Hardware integration persistence (Sprint 6 physical vessel prototype).

Two denormalized tables, consistent with the fusion_results precedent:

- ``hardware_telemetry`` — one row per accepted ESP32 heartbeat. Raw 3-axis
  readings are stored as JSON columns; the ESP32 re-sends its whole window
  after a failed POST, so ``(device_id, sequence)`` is deduplicated on write.
- ``hardware_commands`` — one row per risk-driven alert command. Commands are
  generated from real Fusion Engine output (see app/services/fusion/...) and
  polled by the ESP32, which acknowledges with ``acked_at``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class HardwareTelemetryRecord(Base):
    __tablename__ = "hardware_telemetry"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    timestamp_ms: Mapped[int] = mapped_column(Integer)
    firmware_version: Mapped[str] = mapped_column(String(32))
    uptime_s: Mapped[int] = mapped_column(Integer)
    wifi_rssi_dbm: Mapped[int | None] = mapped_column(Integer, nullable=True)

    accelerometer: Mapped[dict[str, Any]] = mapped_column(JSON)
    gyroscope: Mapped[dict[str, Any]] = mapped_column(JSON)
    magnetic_field: Mapped[dict[str, Any]] = mapped_column(JSON)
    sensor_status: Mapped[dict[str, Any]] = mapped_column(JSON)
    device_status: Mapped[str] = mapped_column(String(16))


class HardwareCommandRecord(Base):
    __tablename__ = "hardware_commands"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    command: Mapped[str] = mapped_column(String(16))
    risk_tier: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(256))
    nav_advisory: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    acked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
