"""Pydantic schemas for the health/status endpoint."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class SystemStatus(BaseModel):
    """Response shape for GET /api/v1/health."""

    status: Literal["operational", "degraded", "offline"] = "operational"
    api_version: str = Field(default="v1", serialization_alias="apiVersion")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = {"populate_by_name": True}
