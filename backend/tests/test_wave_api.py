"""Tests for the /api/v1/wave endpoints."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.pipeline import run_wave_pipeline


def _seed_wave_data(db_session: Session, n: int = 5) -> int:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    records = [
        {
            "station_id": None,
            "timestamp": base.replace(hour=i % 24),
            "wave_height_m": 2.0 + i * 0.1,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 8.0,
            "wind_direction_deg": 270.0,
            "water_temp_c": 15.5,
            "air_temp_c": 16.0,
            "atmospheric_pressure_hpa": 1015.0,
            "current_speed_mps": None,
            "source": "NOAA-NDBC-fixture",
            "is_fixture": True,
        }
        for i in range(n)
    ]
    run_wave_pipeline(
        db_session,
        station_code="API-TEST-001",
        station_name="API Test Buoy",
        latitude=36.8,
        longitude=-122.0,
        raw_records=records,
    )
    # station id is always 1 in a fresh test DB
    return 1


def test_list_wave_measurements_returns_paginated_page(
    client: TestClient, db_session: Session
) -> None:
    _seed_wave_data(db_session, n=5)

    response = client.get("/api/v1/wave", params={"pageSize": 2})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert len(body["items"]) == 2
    assert body["pageSize"] == 2


def test_list_wave_measurements_filters_by_station_id(
    client: TestClient, db_session: Session
) -> None:
    station_id = _seed_wave_data(db_session, n=3)

    response = client.get("/api/v1/wave", params={"station_id": station_id})
    assert response.status_code == 200
    assert response.json()["total"] == 3

    response = client.get("/api/v1/wave", params={"station_id": 9999})
    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_get_latest_wave_measurement(client: TestClient, db_session: Session) -> None:
    _seed_wave_data(db_session, n=3)

    response = client.get("/api/v1/wave/latest")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1  # one station


def test_get_latest_wave_measurement_404_for_unknown_station(
    client: TestClient, db_session: Session
) -> None:
    response = client.get("/api/v1/wave/latest", params={"station_id": 9999})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_get_wave_history_orders_ascending(client: TestClient, db_session: Session) -> None:
    station_id = _seed_wave_data(db_session, n=4)

    response = client.get("/api/v1/wave/history", params={"station_id": station_id})

    assert response.status_code == 200
    items = response.json()["items"]
    timestamps = [item["timestamp"] for item in items]
    assert timestamps == sorted(timestamps)
