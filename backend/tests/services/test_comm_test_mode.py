"""Tests for the communication-loss simulation (TEST MODE).

The simulation must behave like a controlled channel failure: telemetry is
acknowledged at the API boundary but never persisted, and the *existing*
sequence-gap loss calculation — not any fabricated number — reports the
resulting loss. See app/services/hardware/comm_test.py.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.hardware import HardwareTelemetryRecord
from app.schemas.hardware import TelemetryRequest, Vector3
from app.services.hardware import service
from app.services.hardware.comm_test import comm_test


@pytest.fixture(autouse=True)
def _clean_comm_test_state():
    """The controller is a process-wide singleton — reset around each test."""
    comm_test.reset()
    yield
    comm_test.reset()


def _telemetry(device_id: str = "esp32-001", sequence: int = 1) -> TelemetryRequest:
    return TelemetryRequest(
        device_id=device_id,
        sequence=sequence,
        timestamp_ms=10_000 + sequence,
        firmware_version="1.0.0",
        uptime_s=42,
        accelerometer=Vector3(x=0.1, y=-0.2, z=9.81),
        gyroscope=Vector3(x=0.5, y=0.0, z=-0.3),
        magnetic_field=Vector3(x=48.2, y=1.1, z=-12.4),
        sensor_status={
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "HMC5883L",
        },
    )


def test_simulated_drop_acknowledged_but_not_persisted(db_session: Session) -> None:
    for seq in range(1, 4):
        assert service.record_telemetry(db_session, _telemetry(sequence=seq)).status == "accepted"

    comm_test.start("esp32-001")
    ack = service.record_telemetry(db_session, _telemetry(sequence=4))
    assert ack.status == "simulated_drop"

    rows = db_session.query(HardwareTelemetryRecord).all()
    assert len(rows) == 3  # suppressed packet never reached persistence

    status = comm_test.status()
    assert status.active is True
    assert len(status.dropped) == 1
    assert status.dropped[0].sequence == 4


def test_packet_loss_stats_report_suppressed_sequences(db_session: Session) -> None:
    """Loss numbers come from the unchanged gap math: seqs 1-5 received,
    6-10 observed at the boundary but not delivered → 50%."""
    for seq in range(1, 6):
        service.record_telemetry(db_session, _telemetry(sequence=seq))

    comm_test.start("esp32-001")
    for seq in range(6, 11):
        service.record_telemetry(db_session, _telemetry(sequence=seq))

    stats = service.get_packet_loss_stats(db_session, "esp32-001", window_s=60)
    assert stats.packets_sent == 10
    assert stats.packets_received == 5
    assert stats.packets_lost == 5
    assert stats.packet_loss_pct == 50.0
    assert stats.min_sequence == 1
    assert stats.max_sequence == 10


def test_stats_reach_full_loss_once_received_window_empties(db_session: Session) -> None:
    """With every packet suppressed and pre-blackout records aged out of the
    window, the real calculation converges to 100% — no special-casing."""
    for seq in range(1, 6):
        service.record_telemetry(db_session, _telemetry(sequence=seq))
    # Age the received records out of the stats window (as time would).
    db_session.query(HardwareTelemetryRecord).update(
        {"received_at": datetime.now(UTC) - timedelta(seconds=120)}
    )
    db_session.commit()

    comm_test.start("esp32-001")
    for seq in range(6, 11):
        service.record_telemetry(db_session, _telemetry(sequence=seq))

    stats = service.get_packet_loss_stats(db_session, "esp32-001", window_s=60)
    assert stats.packets_received == 0
    assert stats.packets_sent == 5
    assert stats.packets_lost == 5
    assert stats.packet_loss_pct == 100.0


def test_stop_restores_live_telemetry_flow(db_session: Session) -> None:
    comm_test.start("esp32-001")
    service.record_telemetry(db_session, _telemetry(sequence=1))
    assert comm_test.status().active is True

    comm_test.stop()
    ack = service.record_telemetry(db_session, _telemetry(sequence=2))
    assert ack.status == "accepted"
    rows = db_session.query(HardwareTelemetryRecord).all()
    assert [r.sequence for r in rows] == [2]

    # Suppressed packets remain visible until they age out of the window,
    # exactly like gaps from a real outage.
    stats = service.get_packet_loss_stats(db_session, "esp32-001", window_s=60)
    assert stats.packets_sent == 2
    assert stats.packets_received == 1
    assert stats.packets_lost == 1


def test_simulation_is_isolated_per_device(db_session: Session) -> None:
    comm_test.start("esp32-001")

    # Another device is completely unaffected.
    other = service.record_telemetry(db_session, _telemetry(device_id="esp32-002", sequence=1))
    assert other.status == "accepted"

    service.record_telemetry(db_session, _telemetry(sequence=1))  # dropped
    stats_other = service.get_packet_loss_stats(db_session, "esp32-002", window_s=60)
    assert stats_other.packets_sent == 1
    assert stats_other.packets_received == 1
    assert stats_other.packets_lost == 0


def test_history_buckets_include_suppressed_packets(db_session: Session) -> None:
    for seq in range(1, 4):
        service.record_telemetry(db_session, _telemetry(sequence=seq))
    comm_test.start("esp32-001")
    for seq in range(4, 7):
        service.record_telemetry(db_session, _telemetry(sequence=seq))

    history = service.get_packet_loss_history(db_session, "esp32-001", window_s=60, bucket_s=10)
    total_sent = sum(p.packets_sent for p in history)
    total_received = sum(p.packets_received for p in history)
    total_lost = sum(p.packets_lost for p in history)
    assert (total_sent, total_received, total_lost) == (6, 3, 3)


# --- HTTP contract -------------------------------------------------------------


def test_comm_test_endpoints_round_trip(client: TestClient) -> None:
    started = client.post("/api/v1/hardware/comm-test/start", params={"device_id": "esp32-001"})
    assert started.status_code == 200
    body = started.json()
    assert body["active"] is True
    assert body["deviceId"] == "esp32-001"
    assert body["startedAt"] is not None

    status = client.get("/api/v1/hardware/comm-test/status").json()
    assert status["active"] is True

    stopped = client.post("/api/v1/hardware/comm-test/stop")
    assert stopped.status_code == 200
    assert stopped.json()["active"] is False


def test_start_is_idempotent(client: TestClient) -> None:
    first = client.post("/api/v1/hardware/comm-test/start").json()
    second = client.post("/api/v1/hardware/comm-test/start").json()
    assert first["startedAt"] == second["startedAt"]
    assert second["active"] is True


def test_telemetry_post_returns_simulated_drop_over_http(client: TestClient) -> None:
    payload = {
        "device_id": "esp32-001",
        "sequence": 99,
        "timestamp_ms": 10_000,
        "firmware_version": "1.0.0",
        "uptime_s": 42,
        "accelerometer": {"x": 0.1, "y": -0.2, "z": 9.81},
        "gyroscope": {"x": 0.5, "y": 0.0, "z": -0.3},
        "magnetic_field": {"x": 48.2, "y": 1.1, "z": -12.4},
        "sensor_status": {"mpu6050": "ok", "magnetometer": "ok", "magnetometer_model": "HMC5883L"},
        "device_status": "online",
    }
    client.post("/api/v1/hardware/comm-test/start")

    response = client.post("/api/v1/hardware/telemetry", json=payload)
    # The ESP32 sees a normal success (no retry), but the packet was not stored.
    assert response.status_code == 201
    assert response.json()["status"] == "simulated_drop"

    listed = client.get("/api/v1/hardware/telemetry", params={"device_id": "esp32-001"}).json()
    assert listed == []

    packet_loss = client.get(
        "/api/v1/hardware/packet-loss", params={"device_id": "esp32-001", "window": 60}
    ).json()
    assert packet_loss["packetsSent"] == 1
    assert packet_loss["packetsReceived"] == 0
    assert packet_loss["packetsLost"] == 1
    assert packet_loss["packetLossPct"] == 100.0
