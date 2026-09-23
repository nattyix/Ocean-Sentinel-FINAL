"""Tests for the Navigation Decision Support geometry (Sprint 6).

Deterministic geometry — every expectation below is derived by hand from the
great-circle cone test described in app/services/navigation/advisory.py, so
the tests pin the math, not a reimplementation of it.
"""

import pytest

from app.services.navigation.advisory import bearing_deg, evaluate_route

# At the equator, 1 degree of longitude ~= 111.19 km.
_LON_DEG_KM = 111.19


def test_bearing_deg_cardinal_directions() -> None:
    assert bearing_deg(0.0, 0.0, 0.0, 0.1) == pytest.approx(90.0, abs=0.5)
    assert bearing_deg(0.0, 0.0, 0.1, 0.0) == pytest.approx(0.0, abs=0.5)
    assert bearing_deg(0.0, 0.0, 0.0, -0.1) == pytest.approx(270.0, abs=0.5)


def test_course_head_on_into_hazard_detects_intersection() -> None:
    # Hazard 22.2 km due east; heading straight at it.
    result = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=90.0,
        hazard_lat=0.0,
        hazard_lon=0.2,
        hazard_radius_km=10.0,
    )
    assert result.status == "advisory"
    assert result.course_clear is False
    assert result.hazard_detected is True
    assert result.distance_to_hazard_km == pytest.approx(22.2, abs=0.5)
    assert result.course_alteration_deg is not None
    assert abs(result.course_alteration_deg) == pytest.approx(26.7, abs=1.0)
    assert "intersects" in result.message


def test_course_skimming_hazard_recommends_port_turn() -> None:
    # Heading 100 deg (10 deg south of the hazard bearing 90 deg): the nearest
    # clearing edge is the starboard cone edge at ~116.7 deg -> ~16.7 deg starboard.
    result = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=100.0,
        hazard_lat=0.0,
        hazard_lon=0.2,
        hazard_radius_km=10.0,
    )
    assert result.status == "advisory"
    assert result.course_clear is False
    assert result.alteration_direction == "starboard"
    assert result.course_alteration_deg == pytest.approx(16.7, abs=1.0)
    assert result.recommended_heading_deg == pytest.approx(116.7, abs=1.0)
    assert "starboard" in result.message


def test_course_away_from_hazard_is_clear() -> None:
    result = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=180.0,
        hazard_lat=0.0,
        hazard_lon=0.2,
        hazard_radius_km=10.0,
    )
    assert result.status == "clear"
    assert result.course_clear is True
    assert result.hazard_detected is False
    assert result.alteration_direction == "none"
    assert "does not intersect" in result.message


def test_vessel_inside_hazard_zone_is_critical() -> None:
    result = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=90.0,
        hazard_lat=0.0,
        hazard_lon=0.05,
        hazard_radius_km=10.0,
    )
    assert result.status == "critical"
    assert result.course_clear is False
    assert "inside" in result.message
    assert result.course_alteration_deg == pytest.approx(90.0)


def test_safety_margin_extends_effective_radius() -> None:
    # Heading 55 deg sits 35 deg from the hazard bearing (90 deg). Without a
    # margin the half-angle is ~26.7 deg so the course is clear; with a 1.5x
    # margin the effective radius grows the half-angle to ~42.5 deg and the
    # same course is correctly flagged as intersecting.
    clear = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=55.0,
        hazard_lat=0.0,
        hazard_lon=0.2,
        hazard_radius_km=10.0,
        safety_margin=1.0,
    )
    assert clear.course_clear is True

    margined = evaluate_route(
        vessel_lat=0.0,
        vessel_lon=0.0,
        heading_deg=55.0,
        hazard_lat=0.0,
        hazard_lon=0.2,
        hazard_radius_km=10.0,
        safety_margin=1.5,
    )
    assert margined.course_clear is False
