"""HTTP-level tests for the Sprint 6 hardware integration API.

Covers the full ESP32 loop over the wire: telemetry POST + duplicate
protection, status (online/offline), command create/poll/ack, validation, and
the integration with the real Fusion Engine (every /fusion/predict dispatch).
"""

from fastapi.testclient import TestClient


def _telemetry_payload(device_id: str = "esp32-001", sequence: int = 1) -> dict:
    return {
        "device_id": device_id,
        "sequence": sequence,
        "timestamp_ms": 10_000,
        "firmware_version": "1.0.0",
        "uptime_s": 42,
        "accelerometer": {"x": 0.1, "y": -0.2, "z": 9.81},
        "gyroscope": {"x": 0.5, "y": 0.0, "z": -0.3},
        "magnetic_field": {"x": 48.2, "y": 1.1, "z": -12.4},
        "sensor_status": {
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "HMC5883L",
        },
        "device_status": "online",
    }


def test_telemetry_post_and_duplicate(client: TestClient) -> None:
    first = client.post("/api/v1/hardware/telemetry", json=_telemetry_payload())
    assert first.status_code == 201
    assert first.json()["status"] == "accepted"

    second = client.post("/api/v1/hardware/telemetry", json=_telemetry_payload())
    assert second.status_code == 201
    assert second.json()["status"] == "duplicate"


def test_telemetry_validation_requires_sensor_fields(client: TestClient) -> None:
    payload = _telemetry_payload()
    del payload["accelerometer"]
    response = client.post("/api/v1/hardware/telemetry", json=payload)
    assert response.status_code == 422


def test_real_wifi_rssi_is_persisted_and_returned(client: TestClient) -> None:
    payload = _telemetry_payload()
    payload["wifi_rssi_dbm"] = -63
    assert client.post("/api/v1/hardware/telemetry", json=payload).status_code == 201

    history = client.get(
        "/api/v1/hardware/telemetry", params={"device_id": "esp32-001", "limit": 1}
    ).json()
    assert history[0]["wifiRssiDbm"] == -63

    status = client.get("/api/v1/hardware/status", params={"device_id": "esp32-001"}).json()
    assert status["lastTelemetry"]["wifiRssiDbm"] == -63


def test_wifi_rssi_is_optional_and_range_validated(client: TestClient) -> None:
    accepted = client.post("/api/v1/hardware/telemetry", json=_telemetry_payload())
    assert accepted.status_code == 201

    for invalid_rssi in (-128, 1):
        payload = _telemetry_payload(sequence=invalid_rssi + 200)
        payload["wifi_rssi_dbm"] = invalid_rssi
        assert client.post("/api/v1/hardware/telemetry", json=payload).status_code == 422


def test_telemetry_rejects_out_of_range_vector(client: TestClient) -> None:
    payload = _telemetry_payload()
    payload["accelerometer"] = {"x": 1e12, "y": 0, "z": 0}
    response = client.post("/api/v1/hardware/telemetry", json=payload)
    assert response.status_code == 422


def test_status_reflects_recent_telemetry(client: TestClient) -> None:
    client.post("/api/v1/hardware/telemetry", json=_telemetry_payload())
    response = client.get("/api/v1/hardware/status", params={"device_id": "esp32-001"})
    assert response.status_code == 200
    body = response.json()
    assert body["online"] is True
    assert body["deviceId"] == "esp32-001"
    assert body["lastTelemetry"]["sensorStatus"]["mpu6050"] == "ok"


def test_status_offline_without_telemetry(client: TestClient) -> None:
    response = client.get("/api/v1/hardware/status", params={"device_id": "esp32-ghost"})
    assert response.status_code == 200
    assert response.json()["online"] is False
    assert response.json()["lastTelemetry"] is None


def test_hardware_query_limits_are_bounded(client: TestClient) -> None:
    assert (
        client.get("/api/v1/hardware/telemetry", params={"device_id": "x", "limit": 0}).status_code
        == 422
    )
    assert (
        client.get("/api/v1/hardware/commands", params={"device_id": "x", "limit": 201}).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/hardware/packet-loss", params={"device_id": "x", "window": 0}
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/hardware/packet-loss/history",
            params={"device_id": "x", "window": 60, "bucket": 0},
        ).status_code
        == 422
    )


def test_packet_loss_without_observations_is_not_reported_reliable(client: TestClient) -> None:
    stats = client.get("/api/v1/hardware/packet-loss", params={"device_id": "esp32-missing"}).json()
    assert stats["isConnected"] is False
    assert stats["packetLossPct"] == 100.0

    history = client.get(
        "/api/v1/hardware/packet-loss/history", params={"device_id": "esp32-missing"}
    ).json()
    assert history == []


def test_command_create_poll_ack_flow(client: TestClient) -> None:
    created = client.post(
        "/api/v1/hardware/command",
        json={"device_id": "esp32-001", "risk_tier": "HIGH", "source": "demo"},
    )
    assert created.status_code == 201
    command = created.json()
    assert command["command"] == "CRITICAL"
    assert command["riskTier"] == "HIGH"

    polled = client.get("/api/v1/hardware/command", params={"device_id": "esp32-001"})
    assert polled.status_code == 200
    assert polled.json()["commandId"] == command["commandId"]

    acked = client.post(
        "/api/v1/hardware/command/ack",
        json={"device_id": "esp32-001", "command_id": command["commandId"]},
    )
    assert acked.status_code == 200
    assert acked.json()["ackedAt"] is not None


def test_command_includes_nav_advisory(client: TestClient) -> None:
    created = client.post(
        "/api/v1/hardware/command",
        json={
            "device_id": "esp32-001",
            "risk_tier": "CRITICAL",
            "source": "demo",
            "nav_advisory": {
                "course_clear": False,
                "hazard_detected": True,
                "message": (
                    "Current route intersects predicted hazard zone — "
                    "alter course 18° starboard."
                ),
                "recommended_heading_deg": 108.0,
                "course_alteration_deg": 18.0,
                "alteration_direction": "starboard",
                "distance_to_hazard_km": 12.4,
            },
        },
    )
    assert created.status_code == 201
    assert created.json()["nav_advisory"]["alteration_direction"] == "starboard"


def test_command_poll_404_when_none_issued(client: TestClient) -> None:
    response = client.get("/api/v1/hardware/command", params={"device_id": "esp32-001"})
    assert response.status_code == 404


def test_command_ack_404_for_unknown_id(client: TestClient) -> None:
    response = client.post(
        "/api/v1/hardware/command/ack",
        json={"device_id": "esp32-001", "command_id": 12345},
    )
    assert response.status_code == 404


def test_command_rejects_invalid_risk_tier(client: TestClient) -> None:
    response = client.post(
        "/api/v1/hardware/command",
        json={"device_id": "esp32-001", "risk_tier": "SUPER_CRITICAL"},
    )
    assert response.status_code == 422


def test_navigation_advisory_clear_case(client: TestClient) -> None:
    response = client.post(
        "/api/v1/navigation/advisory",
        json={
            "vessel_lat": 0.0,
            "vessel_lon": 0.0,
            "vessel_heading_deg": 180.0,
            "hazard_center_lat": 0.0,
            "hazard_center_lon": 0.2,
            "hazard_radius_km": 10.0,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["courseClear"] is True
    assert "does not intersect" in body["message"]


def test_navigation_advisory_intersection_case(client: TestClient) -> None:
    response = client.post(
        "/api/v1/navigation/advisory",
        json={
            "vessel_lat": 0.0,
            "vessel_lon": 0.0,
            "vessel_heading_deg": 90.0,
            "hazard_center_lat": 0.0,
            "hazard_center_lon": 0.2,
            "hazard_radius_km": 10.0,
            "risk_tier": "HIGH",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["courseClear"] is False
    assert body["hazardDetected"] is True
    assert body["riskTier"] == "HIGH"
    assert "alter course" in body["message"]


def test_fusion_predict_auto_dispatches_hardware_command(client: TestClient) -> None:
    client.post("/api/v1/fusion/predict", json={})
    response = client.get("/api/v1/hardware/command", params={"device_id": "esp32-001"})
    assert response.status_code == 200
    command = response.json()
    assert command["command"] == "SAFE"
    assert command["source"] == "fusion"
