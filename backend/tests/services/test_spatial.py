"""Tests for app.services.features.spatial."""

from app.services.features.spatial import haversine_distance_km, nearest_station


def test_haversine_distance_same_point_is_zero() -> None:
    assert haversine_distance_km(36.8, -122.0, 36.8, -122.0) == 0.0


def test_haversine_distance_known_pair() -> None:
    # San Francisco to Los Angeles is roughly 550-560 km great-circle.
    distance = haversine_distance_km(37.7749, -122.4194, 34.0522, -118.2437)
    assert 550 < distance < 570


def test_nearest_station_returns_closest() -> None:
    candidates = [(1, 36.8, -122.0), (2, 40.0, -74.0), (3, 36.81, -122.01)]
    result = nearest_station(36.8, -122.0, candidates)
    assert result is not None
    station_id, distance_km = result
    assert station_id in (1, 3)
    assert distance_km < 5


def test_nearest_station_empty_candidates_returns_none() -> None:
    assert nearest_station(0.0, 0.0, []) is None
