"""Tests for /api/v1/datasets/status and /api/v1/health/data."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.pipeline import run_communication_pipeline, run_wave_pipeline


def test_datasets_status_reflects_empty_db(client: TestClient) -> None:
    response = client.get("/api/v1/datasets/status")

    assert response.status_code == 200
    body = response.json()
    assert body["wave"]["rowCount"] == 0
    assert body["geomagnetic"]["rowCount"] == 0
    assert "generatedAt" in body


def test_datasets_status_reflects_seeded_data(client: TestClient, db_session: Session) -> None:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    run_wave_pipeline(
        db_session,
        station_code="STATUS-TEST-001",
        station_name="Status Test Buoy",
        latitude=36.8,
        longitude=-122.0,
        raw_records=[
            {
                "station_id": None,
                "timestamp": base,
                "wave_height_m": 2.0,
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
        ],
    )

    response = client.get("/api/v1/datasets/status")
    body = response.json()
    assert body["wave"]["rowCount"] == 1
    assert body["wave"]["fixtureRowCount"] == 1
    assert body["wave"]["stationCount"] == 1


def test_health_data_passes_on_clean_seeded_data(client: TestClient, db_session: Session) -> None:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    run_wave_pipeline(
        db_session,
        station_code="HEALTH-TEST-001",
        station_name="Health Test Buoy",
        latitude=36.8,
        longitude=-122.0,
        raw_records=[
            {
                "station_id": None,
                "timestamp": base,
                "wave_height_m": 2.0,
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
        ],
    )

    response = client.get("/api/v1/health/data")

    assert response.status_code == 200
    reports = response.json()
    wave_report = next(r for r in reports if r["pillar"] == "wave")
    assert wave_report["allPassed"] is True


def test_communication_endpoint_lists_simulated_events(
    client: TestClient, db_session: Session
) -> None:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    run_communication_pipeline(
        db_session,
        station_code="COMM-API-TEST",
        station_name="Comm API Test Relay",
        latitude=36.8,
        longitude=-122.0,
        raw_records=[
            {
                "station_id": None,
                "timestamp": base,
                "latency_ms": 450.0,
                "packet_loss_pct": 0.5,
                "signal_strength_dbm": -85.0,
                "satellite_link_up": True,
                "dropout_duration_s": 0.0,
                "is_simulated": True,
                "injected_anomaly_type": None,
            }
        ],
    )

    response = client.get("/api/v1/communication")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["is_simulated"] is True
