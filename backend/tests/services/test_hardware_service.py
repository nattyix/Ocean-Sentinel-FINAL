"""Tests for the hardware integration service (Sprint 6).

Uses the shared in-memory SQLite ``db_session`` fixture — the same faithful
stand-in the rest of the test suite runs against.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.hardware import HardwareTelemetryRecord
from app.schemas.fusion import MaritimeRisk
from app.schemas.hardware import (
    CommandAckRequest,
    CommandRequest,
    NavigationAdvisoryIn,
    TelemetryRequest,
    Vector3,
)
from app.services.hardware import service


def _telemetry(device_id: str = "esp32-001", sequence: int = 1) -> TelemetryRequest:
    return TelemetryRequest(
        device_id=device_id,
        sequence=sequence,
        timestamp_ms=10_000,
        firmware_version="1.0.0",
        uptime_s=42,
        wifi_rssi_dbm=-63,
        accelerometer=Vector3(x=0.1, y=-0.2, z=9.81),
        gyroscope=Vector3(x=0.5, y=0.0, z=-0.3),
        magnetic_field=Vector3(x=48.2, y=1.1, z=-12.4),
        sensor_status={
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "HMC5883L",
        },
    )


def test_record_telemetry_and_duplicate_dedup(db_session: Session) -> None:
    first = service.record_telemetry(db_session, _telemetry())
    assert first.status == "accepted"

    second = service.record_telemetry(db_session, _telemetry())
    assert second.status == "duplicate"

    rows = db_session.query(HardwareTelemetryRecord).all()
    assert len(rows) == 1
    assert rows[0].wifi_rssi_dbm == -63


def test_duplicate_only_counts_same_sequence(db_session: Session) -> None:
    service.record_telemetry(db_session, _telemetry(sequence=1))
    service.record_telemetry(db_session, _telemetry(sequence=2))
    rows = db_session.query(HardwareTelemetryRecord).all()
    assert len(rows) == 2


def test_status_without_telemetry_is_offline(db_session: Session) -> None:
    status = service.get_device_status(db_session, "esp32-001")
    assert status.online is False
    assert status.last_seen is None
    assert status.last_telemetry is None


def test_status_online_after_recent_telemetry(db_session: Session) -> None:
    service.record_telemetry(db_session, _telemetry())
    status = service.get_device_status(db_session, "esp32-001", online_timeout_s=15)
    assert status.online is True
    assert status.last_seen is not None
    assert status.last_telemetry is not None
    assert status.last_telemetry.sensor_status.mpu6050 == "ok"


def test_status_offline_when_heartbeat_stale(db_session: Session) -> None:
    stale = _telemetry()
    service.record_telemetry(db_session, stale)
    db_session.query(HardwareTelemetryRecord).update(
        {"received_at": datetime.now(UTC) - timedelta(seconds=60)}
    )
    db_session.commit()
    status = service.get_device_status(db_session, "esp32-001", online_timeout_s=15)
    assert status.online is False
    assert status.seconds_since_last_seen is not None
    assert status.seconds_since_last_seen > 15


def test_command_maps_moderate_to_warning(db_session: Session) -> None:
    command = service.create_command(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.MODERATE)
    )
    assert command.command.value == "WARNING"
    assert command.risk_tier == MaritimeRisk.MODERATE


def test_command_maps_high_to_critical_with_advisory(db_session: Session) -> None:
    advisory = NavigationAdvisoryIn(
        course_clear=False,
        hazard_detected=True,
        message="Alter course 18 deg starboard.",
        recommended_heading_deg=108.0,
        course_alteration_deg=18.0,
        alteration_direction="starboard",
        distance_to_hazard_km=12.4,
    )
    command = service.create_command(
        db_session,
        CommandRequest(
            device_id="esp32-001",
            risk_tier=MaritimeRisk.HIGH,
            source="demo",
            nav_advisory=advisory,
        ),
    )
    assert command.command.value == "CRITICAL"
    assert command.nav_advisory is not None
    assert command.nav_advisory.alteration_direction == "starboard"
    assert "buzzer" in command.message


def test_latest_command_and_ack(db_session: Session) -> None:
    service.create_command(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.SAFE)
    )
    latest = service.create_command(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.HIGH)
    )

    polled = service.get_latest_command(db_session, "esp32-001")
    assert polled is not None
    assert polled.command_id == latest.command_id
    assert polled.acked_at is None

    acked = service.ack_command(
        db_session, CommandAckRequest(device_id="esp32-001", command_id=latest.command_id)
    )
    assert acked is not None
    assert acked.acked_at is not None

    # ACKing twice is idempotent.
    again = service.ack_command(
        db_session, CommandAckRequest(device_id="esp32-001", command_id=latest.command_id)
    )
    assert again is not None
    assert again.acked_at == acked.acked_at


def test_ack_unknown_command_returns_none(db_session: Session) -> None:
    assert (
        service.ack_command(db_session, CommandAckRequest(device_id="esp32-001", command_id=999))
        is None
    )


def test_command_history_orders_by_latest(db_session: Session) -> None:
    service.create_command(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.SAFE)
    )
    service.create_command(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.CRITICAL)
    )
    history = service.list_command_history(db_session, "esp32-001")
    assert len(history) == 2
    assert history[0].command.value == "CRITICAL"
    assert history[1].command.value == "SAFE"


def test_dispatch_for_fusion_result_wrapper(db_session: Session) -> None:
    command = service.dispatch_for_fusion_result(
        db_session, CommandRequest(device_id="esp32-001", risk_tier=MaritimeRisk.CRITICAL)
    )
    assert command.command.value == "CRITICAL"
