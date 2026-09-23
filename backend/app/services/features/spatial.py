"""Spatial feature primitives shared across pillars.

Sprint 2 ships the general-purpose distance primitive; pillar-specific
spatial features that need real reference data (e.g. "distance to nearest
shore" needs a coastline dataset, "distance to nearest MPA" needs zone
boundaries) are deferred to Sprint 3+ when those reference datasets are
actually sourced, per the SDD's real-data-only principle.
"""

import math

_EARTH_RADIUS_KM = 6371.0


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points, in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return _EARTH_RADIUS_KM * c


def nearest_station(
    latitude: float,
    longitude: float,
    candidates: list[tuple[int, float, float]],
) -> tuple[int, float] | None:
    """Return (station_id, distance_km) of the closest candidate station, or None if empty."""
    if not candidates:
        return None

    nearest_id, nearest_km = None, math.inf
    for station_id, lat, lon in candidates:
        distance = haversine_distance_km(latitude, longitude, lat, lon)
        if distance < nearest_km:
            nearest_id, nearest_km = station_id, distance
    assert nearest_id is not None
    return nearest_id, nearest_km
