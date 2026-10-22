"""Application-level software alert schemas.

Defines the API contract for alerts generated from Fusion Engine results.

These alerts are separate from the physical hardware command system.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AlertLevel(str):
    """Software alert severity levels."""

    INFO = "info"
    ADVISORY = "advisory"
    URGENT = "urgent"


class AlertCreate(BaseModel):
    """Internal payload used when creating a software alert."""

    alert_level: Literal["info", "advisory", "urgent"]
    risk_tier: str
    risk_score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    title: str
    message: str
    affected_modules: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    consistency: dict[str, Any] | None = None


class AlertResponse(BaseModel):
    """Software alert returned by the API."""

    id: int
    created_at: datetime
    alert_level: Literal["info", "advisory", "urgent"]
    risk_tier: str
    risk_score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    title: str
    message: str
    affected_modules: list[str]
    evidence: list[str]
    consistency: dict[str, Any] | None = None
    acknowledged_at: datetime | None = None


class AlertAcknowledgeResponse(BaseModel):
    """Result returned after acknowledging an alert."""

    id: int
    acknowledged_at: datetime
