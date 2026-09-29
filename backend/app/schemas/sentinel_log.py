"""Read-only operational event contract for the Sentinel Log."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class EventType(StrEnum):
    TELEMETRY = "TELEMETRY"
    SENSOR = "SENSOR"
    COMMUNICATION = "COMMUNICATION"
    AI_DETECTION = "AI_DETECTION"
    FUSION = "FUSION"
    COMMAND = "COMMAND"
    ACKNOWLEDGEMENT = "ACKNOWLEDGEMENT"
    SYSTEM = "SYSTEM"
    ERROR = "ERROR"


class EventSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"


class EventProvenance(StrEnum):
    REAL = "REAL"
    DERIVED = "DERIVED"
    SIMULATED = "SIMULATED"


class SentinelLogEvent(BaseModel):
    id: str
    timestamp: datetime
    event_type: EventType = Field(serialization_alias="eventType")
    severity: EventSeverity
    provenance: EventProvenance
    title: str
    description: str
    source: str
    device_id: str | None = Field(default=None, serialization_alias="deviceId")
    status: str | None = None
    relationship_id: str | None = Field(default=None, serialization_alias="relationshipId")
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class SentinelLogSummary(BaseModel):
    events: int
    critical: int
    warnings: int
    ai_detections: int = Field(serialization_alias="aiDetections")
    commands: int

    model_config = {"populate_by_name": True}


class SentinelLogResponse(BaseModel):
    items: list[SentinelLogEvent]
    summary: SentinelLogSummary
    generated_at: datetime = Field(serialization_alias="generatedAt")
    has_more: bool = Field(serialization_alias="hasMore")
    devices: list[str]
    sources: list[str]

    model_config = {"populate_by_name": True}
