"""Navigation Decision Support — deterministic route/hazard geometry (Sprint 6).

This is **not** an AI model. It is pure, deterministic geometry: given a
vessel's current position and course over ground (heading), and a hazard zone
(centre + radius), it computes whether the course intersects the zone and, if
so, the smallest heading alteration that clears it.

The "predicted hazard zone" is supplied by the higher-level system (demo mode
/ mission control) — this module only answers "does my current course hit it,
and which way do I turn", so the recommendation is reproducible, testable and
honest about what it is.

Geometry (small-angle cone test on a great circle):
  bearing b  = bearing from vessel to hazard centre
  distance d = great-circle distance vessel -> centre
  half-angle = asin(radius / d)   -- angular radius of the circle as seen
                                    from the vessel's position
  Course intersects iff heading is within [b - half, b + half] (with wrap).
  If it intersects, turn toward the nearer edge: the alteration is the
  smallest signed angle that takes the heading outside the cone.
  Positive alteration = starboard (clockwise / increasing heading).
  Negative alteration = port (counter-clockwise / decreasing heading).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.services.features.spatial import haversine_distance_km

_EARTH_RADIUS_KM = 6371.0


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial great-circle bearing from point 1 to point 2, in degrees [0, 360)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)

    y = math.sin(d_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(d_lambda)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _wrap_180(deg: float) -> float:
    """Normalize an angle to (-180, 180] — the signed shortest-way-round."""
    return ((deg + 180.0) % 360.0) - 180.0


@dataclass
class NavigationAdvisory:
    status: Literal["clear", "advisory", "critical"]
    course_clear: bool
    hazard_detected: bool
    distance_to_hazard_km: float
    bearing_to_hazard_deg: float
    message: str
    recommended_heading_deg: float | None = None
    course_alteration_deg: float | None = None
    alteration_direction: Literal["starboard", "port", "none"] | None = None


def evaluate_route(
    vessel_lat: float,
    vessel_lon: float,
    heading_deg: float,
    hazard_lat: float,
    hazard_lon: float,
    hazard_radius_km: float,
    safety_margin: float = 1.0,
) -> NavigationAdvisory:
    """Evaluate one vessel state against one hazard zone.

    ``safety_margin`` widens the effective radius (e.g. 1.2 = 20% extra
    clearance) so a course is treated as intersecting before the hull would
    physically reach the zone edge — a deliberate, documented conservative
    bias, not a separate phenomenon model.
    """
    heading = heading_deg % 360.0
    effective_radius = max(0.0, hazard_radius_km) * max(0.0, safety_margin)

    distance = haversine_distance_km(vessel_lat, vessel_lon, hazard_lat, hazard_lon)
    bearing = bearing_deg(vessel_lat, vessel_lon, hazard_lat, hazard_lon)

    if distance <= effective_radius:
        # Already inside (or on) the zone: recommend an immediate exit turn.
        return NavigationAdvisory(
            status="critical",
            course_clear=False,
            hazard_detected=True,
            distance_to_hazard_km=round(distance, 2),
            bearing_to_hazard_deg=round(bearing, 1),
            message="Vessel is inside the hazard zone — alter course to exit immediately.",
            recommended_heading_deg=(heading + 90.0) % 360.0,
            course_alteration_deg=90.0,
            alteration_direction="starboard",
        )

    # Angular half-width of the circle as seen from the vessel.
    half = math.degrees(math.asin(min(1.0, effective_radius / distance)))

    signed_to_center = _wrap_180(bearing - heading)
    if abs(signed_to_center) <= half:
        # Course crosses the zone: turn toward the nearer edge.
        to_minus = _wrap_180((bearing - half) - heading)
        to_plus = _wrap_180((bearing + half) - heading)
        alteration = to_minus if abs(to_minus) <= abs(to_plus) else to_plus

        direction: Literal["starboard", "port"] = "starboard" if alteration >= 0 else "port"
        recommended = (heading + alteration) % 360.0
        return NavigationAdvisory(
            status="advisory",
            course_clear=False,
            hazard_detected=True,
            distance_to_hazard_km=round(distance, 2),
            bearing_to_hazard_deg=round(bearing, 1),
            message=(
                "Current route intersects predicted hazard zone — "
                f"alter course {abs(alteration):.0f}° {direction}."
            ),
            recommended_heading_deg=recommended,
            course_alteration_deg=alteration,
            alteration_direction=direction,
        )

    # Course clears the zone.
    return NavigationAdvisory(
        status="clear",
        course_clear=True,
        hazard_detected=False,
        distance_to_hazard_km=round(distance, 2),
        bearing_to_hazard_deg=round(bearing, 1),
        message="Current course does not intersect the predicted hazard zone.",
        recommended_heading_deg=heading,
        course_alteration_deg=0.0,
        alteration_direction="none",
    )
