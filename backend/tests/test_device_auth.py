"""Device authentication tests — X-Device-Token on the ESP32-facing routes.

`require_device_token` is inert while `DEVICE_TOKEN` is unset (which is how the
rest of the suite and local demos run). These tests pin down the other half of
its contract: once a token IS configured, telemetry, the command poll and the
command ack must reject unauthenticated callers with 401, while dashboard-facing
read endpoints stay open.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import dependencies
from app.core.config import Settings

DEVICE_TOKEN = "unit-test-device-token"


def _payload(sequence: int = 1) -> dict[str, object]:
    return {
        "device_id": "esp32-001",
        "sequence": sequence,
        "timestamp_ms": 10_000,
        "firmware_version": "1.1.0",
        "uptime_s": 42,
        "accelerometer": {"x": 0.1, "y": -0.2, "z": 9.81},
        "gyroscope": {"x": 0.5, "y": 0.0, "z": -0.3},
        "magnetic_field": {"x": 48.2, "y": 1.1, "z": -12.4},
        "sensor_status": {
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "QMC5883L",
        },
        "device_status": "online",
    }


@pytest.fixture
def with_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Configure a device token for the duration of one test."""

    settings = Settings(device_token=DEVICE_TOKEN, environment="production")
    monkeypatch.setattr(dependencies, "get_settings", lambda: settings)


def test_telemetry_rejects_missing_token(client: TestClient, with_token: None) -> None:
    assert client.post("/api/v1/hardware/telemetry", json=_payload()).status_code == 401


def test_telemetry_rejects_wrong_token(client: TestClient, with_token: None) -> None:
    response = client.post(
        "/api/v1/hardware/telemetry",
        json=_payload(),
        headers={"X-Device-Token": "not-the-token"},
    )
    assert response.status_code == 401


def test_telemetry_accepts_correct_token(client: TestClient, with_token: None) -> None:
    response = client.post(
        "/api/v1/hardware/telemetry",
        json=_payload(),
        headers={"X-Device-Token": DEVICE_TOKEN},
    )
    assert response.status_code == 201


def test_command_poll_and_ack_require_token(client: TestClient, with_token: None) -> None:
    poll = client.get("/api/v1/hardware/command", params={"device_id": "esp32-001"})
    assert poll.status_code == 401

    ack = client.post(
        "/api/v1/hardware/command/ack",
        json={"device_id": "esp32-001", "command_id": 1},
    )
    assert ack.status_code == 401


def test_dashboard_read_endpoints_stay_open(client: TestClient, with_token: None) -> None:
    status = client.get("/api/v1/hardware/status", params={"device_id": "esp32-001"})
    assert status.status_code == 200

    health = client.get("/api/v1/health")
    assert health.status_code == 200


def test_token_check_inert_when_unset(client: TestClient) -> None:
    response = client.post("/api/v1/hardware/telemetry", json=_payload())
    assert response.status_code == 201
