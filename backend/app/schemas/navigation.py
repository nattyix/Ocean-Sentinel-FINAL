"""Navigation Decision Support schemas (Sprint 6).

The advisory is deterministic geometry — see app/services/navigation/advisory.py.
The only fields here that reference the risk system are optional context
(``risk_tier``) used to phrase the message; the geometry never depends on it.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.fusion import MaritimeRisk


class NavigationAdvisoryRequest(BaseModel):
    vessel_lat: float = Field(ge=-90.0, le=90.0)
    vessel_lon: float = Field(ge=-180.0, le=180.0)
    vessel_heading_deg: float = Field(ge=0.0, le=360.0)
    hazard_center_lat: float = Field(ge=-90.0, le=90.0)
    hazard_center_lon: float = Field(ge=-180.0, le=180.0)
    hazard_radius_km: float = Field(gt=0.0)
    safety_margin: float = Field(default=1.0, ge=1.0, le=2.0)
    risk_tier: MaritimeRisk | None = None


class NavigationAdvisoryResponse(BaseModel):
    status: Literal["clear", "advisory", "critical"]
    course_clear: bool = Field(serialization_alias="courseClear")
    hazard_detected: bool = Field(serialization_alias="hazardDetected")
    distance_to_hazard_km: float = Field(serialization_alias="distanceToHazardKm")
    bearing_to_hazard_deg: float = Field(serialization_alias="bearingToHazardDeg")
    message: str
    recommended_heading_deg: float | None = Field(
        default=None, serialization_alias="recommendedHeadingDeg"
    )
    course_alteration_deg: float | None = Field(
        default=None, serialization_alias="courseAlterationDeg"
    )
    alteration_direction: Literal["starboard", "port", "none"] | None = Field(
        default=None, serialization_alias="alterationDirection"
    )
    risk_tier: MaritimeRisk | None = Field(default=None, serialization_alias="riskTier")

    model_config = {"populate_by_name": True}
