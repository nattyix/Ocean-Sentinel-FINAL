"""Navigation Decision Support endpoints (Sprint 6).

Deterministic geometry advisory: given a vessel pose and a hazard zone,
compute whether the current course intersects the zone and the smallest
clearing alteration. See app/services/navigation/advisory.py for the geometry
and docs/sprint6-hardware.md for how it plugs into the demo.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.navigation import NavigationAdvisoryRequest, NavigationAdvisoryResponse
from app.services.navigation.advisory import evaluate_route

router = APIRouter(prefix="/navigation", tags=["navigation"])


@router.post(
    "/advisory", response_model=NavigationAdvisoryResponse, summary="Route/hazard advisory"
)
def navigation_advisory(request: NavigationAdvisoryRequest) -> NavigationAdvisoryResponse:
    result = evaluate_route(
        vessel_lat=request.vessel_lat,
        vessel_lon=request.vessel_lon,
        heading_deg=request.vessel_heading_deg,
        hazard_lat=request.hazard_center_lat,
        hazard_lon=request.hazard_center_lon,
        hazard_radius_km=request.hazard_radius_km,
        safety_margin=request.safety_margin,
    )
    return NavigationAdvisoryResponse(
        status=result.status,
        course_clear=result.course_clear,
        hazard_detected=result.hazard_detected,
        distance_to_hazard_km=result.distance_to_hazard_km,
        bearing_to_hazard_deg=result.bearing_to_hazard_deg,
        message=result.message,
        recommended_heading_deg=result.recommended_heading_deg,
        course_alteration_deg=result.course_alteration_deg,
        alteration_direction=result.alteration_direction,
        risk_tier=request.risk_tier,
    )
