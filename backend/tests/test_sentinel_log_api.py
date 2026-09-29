"""Sentinel Log aggregation tests over existing durable records."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.fusion import FusionResultRecord
from app.models.hardware import HardwareCommandRecord, HardwareTelemetryRecord
from app.services.hardware.comm_test import comm_test


def _telemetry(
    sequence: int,
    received_at: datetime,
    *,
    uptime: int | None = None,
    timestamp_ms: int | None = None,
    device_id: str = "esp32-001",
    sensor_status: dict[str, str] | None = None,
) -> HardwareTelemetryRecord:
    return HardwareTelemetryRecord(
        device_id=device_id,
        received_at=received_at,
        sequence=sequence,
        timestamp_ms=timestamp_ms if timestamp_ms is not None else sequence * 2_000,
        firmware_version="1.0.0",
        uptime_s=uptime if uptime is not None else sequence * 2,
        wifi_rssi_dbm=-48,
        accelerometer={"x": 0.0, "y": 0.0, "z": 9.81},
        gyroscope={"x": 0.0, "y": 0.0, "z": 0.0},
        magnetic_field={"x": 1.0, "y": 2.0, "z": 3.0},
        sensor_status=sensor_status
        or {"mpu6050": "ok", "magnetometer": "ok", "magnetometer_model": "QMC5883L"},
        device_status="online",
    )


def test_sentinel_log_empty_state(client: TestClient) -> None:
    response = client.get("/api/v1/sentinel-log")
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["summary"]["events"] == 0


def test_sentinel_log_maps_real_commands_ack_and_fusion_ai(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    command = HardwareCommandRecord(
        device_id="esp32-001",
        issued_at=now,
        command="WARNING",
        risk_tier="MODERATE",
        source="fusion",
        message="Fusion MODERATE -> WARNING",
        nav_advisory=None,
        acked_at=now + timedelta(seconds=1),
    )
    fusion = FusionResultRecord(
        prediction_timestamp=now - timedelta(seconds=1),
        overall_risk="MODERATE",
        overall_confidence=0.87,
        risk_score=0.55,
        risk_trend="stable",
        fusion_strategy="weighted_confidence_fusion",
        fusion_latency_ms=12.0,
        contributing_factors={"geomagnetic": 1.0},
        reasoning=["Geomagnetic anomaly"],
        recommendations=[],
        affected_modules=["geomagnetic"],
        module_details=[
            {
                "module": "geomagnetic",
                "risk_score": 0.55,
                "confidence": 0.87,
                "available": True,
                "raw_summary": "Anomaly detected",
            }
        ],
        risk_timeline=[],
        consistency=[],
    )
    db_session.add_all([command, fusion])
    db_session.commit()

    body = client.get("/api/v1/sentinel-log").json()
    types = [item["eventType"] for item in body["items"]]
    assert types == ["ACKNOWLEDGEMENT", "COMMAND", "AI_DETECTION", "FUSION"]
    assert body["items"][0]["provenance"] == "REAL"
    assert body["summary"] == {
        "events": 4,
        "critical": 0,
        "warnings": 3,
        "aiDetections": 1,
        "commands": 1,
    }


def test_sentinel_log_telemetry_is_opt_in_and_derives_recovery(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    db_session.add_all([_telemetry(10, now), _telemetry(14, now + timedelta(seconds=12))])
    db_session.commit()

    operational = client.get("/api/v1/sentinel-log").json()["items"]
    assert [item["eventType"] for item in operational] == ["COMMUNICATION"]
    assert operational[0]["provenance"] == "DERIVED"
    assert operational[0]["metadata"]["missingSequences"] == 3

    with_telemetry = client.get("/api/v1/sentinel-log", params={"include_telemetry": True}).json()[
        "items"
    ]
    assert sum(item["eventType"] == "TELEMETRY" for item in with_telemetry) == 2


def test_sentinel_log_filters_and_bounds(client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    db_session.add(_telemetry(1, now))
    db_session.commit()
    assert client.get("/api/v1/sentinel-log", params={"limit": 0}).status_code == 422
    items = client.get(
        "/api/v1/sentinel-log",
        params={"include_telemetry": True, "event_type": "TELEMETRY", "search": "esp32-001"},
    ).json()["items"]
    assert len(items) == 1


def test_out_of_order_sequence_is_not_reported_as_restart(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    # Sequence 40 carries a *later* device timestamp than 41, so it is a delayed
    # packet, not a reboot. Only a genuine uptime reset or a device clock that
    # moved forward alongside a sequence reset counts as a restart.
    db_session.add_all(
        [
            _telemetry(40, now, uptime=80, timestamp_ms=90_000),
            _telemetry(41, now + timedelta(seconds=2), uptime=82, timestamp_ms=92_000),
            _telemetry(40, now + timedelta(seconds=3), uptime=83, timestamp_ms=90_000),
        ]
    )
    db_session.commit()

    items = client.get("/api/v1/sentinel-log").json()["items"]
    titles = [item["title"] for item in items]
    assert "Out-of-order telemetry receipt" in titles
    assert "Device restart detected" not in titles


def test_uptime_reset_is_reported_as_restart(client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    db_session.add_all(
        [
            _telemetry(10, now, uptime=600, timestamp_ms=600_000),
            _telemetry(1, now + timedelta(seconds=2), uptime=4, timestamp_ms=4_000),
        ]
    )
    db_session.commit()

    items = client.get("/api/v1/sentinel-log").json()["items"]
    restart = next(item for item in items if item["title"] == "Device restart detected")
    assert restart["provenance"] == "DERIVED"
    assert restart["metadata"]["previousUptimeS"] == 600
    assert restart["metadata"]["uptimeS"] == 4


def test_sensor_model_change_is_not_reported_as_failure(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    healthy = {"mpu6050": "ok", "magnetometer": "ok", "magnetometer_model": "QMC5883L"}
    swapped = {"mpu6050": "ok", "magnetometer": "ok", "magnetometer_model": "HMC5883L"}
    failed = {"mpu6050": "fail", "magnetometer": "ok", "magnetometer_model": "QMC5883L"}
    db_session.add_all(
        [
            _telemetry(1, now, sensor_status=healthy),
            _telemetry(2, now + timedelta(seconds=1), sensor_status=swapped),
            _telemetry(3, now + timedelta(seconds=2), sensor_status=failed),
        ]
    )
    db_session.commit()

    items = client.get("/api/v1/sentinel-log").json()["items"]
    changes = [item for item in items if item["eventType"] == "SENSOR"]
    # A magnetometer model change is not a health transition, so only the real
    # mpu6050 failure is reported. Model text can never be mistaken for a state.
    assert len(changes) == 1
    assert changes[0]["severity"] == "ERROR"
    assert changes[0]["status"] == "FAILED"
    assert changes[0]["metadata"]["sensorStatus"]["mpu6050"] == "fail"


def test_demo_commands_are_marked_simulated(client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    db_session.add_all(
        [
            HardwareCommandRecord(
                device_id="esp32-001",
                issued_at=now,
                command="SIREN_ON",
                risk_tier="CRITICAL",
                source="demo",
                message="Communication-loss demo",
                nav_advisory=None,
                acked_at=None,
            ),
            HardwareCommandRecord(
                device_id="esp32-001",
                issued_at=now,
                command="WARNING",
                risk_tier="WARNING",
                source="fusion",
                message="Fusion WARNING -> WARNING",
                nav_advisory=None,
                acked_at=None,
            ),
        ]
    )
    db_session.commit()

    items = client.get("/api/v1/sentinel-log").json()["items"]
    by_command = {item["metadata"]["command"]: item for item in items}
    assert by_command["SIREN_ON"]["provenance"] == "SIMULATED"
    assert by_command["SIREN_ON"]["source"] == "Demo Control"
    assert by_command["WARNING"]["provenance"] == "REAL"
    # risk_tier WARNING must surface as a warning, not info.
    assert by_command["WARNING"]["severity"] == "WARNING"


def test_communication_test_gap_is_marked_simulated(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    db_session.add_all(
        [
            _telemetry(20, now),
            _telemetry(30, now + timedelta(seconds=20), timestamp_ms=100_000),
        ]
    )
    db_session.commit()

    derived = client.get("/api/v1/sentinel-log").json()["items"]
    assert derived[0]["provenance"] == "DERIVED"
    assert derived[0]["title"] == "Telemetry receipt gap ended"

    comm_test.start("esp32-001")
    try:
        for sequence in (21, 22, 23):
            comm_test.record_drop("esp32-001", sequence)
    finally:
        comm_test.stop()

    simulated = client.get("/api/v1/sentinel-log").json()["items"]
    assert simulated[0]["provenance"] == "SIMULATED"
    assert simulated[0]["title"] == "Communication test stream restored"
    assert simulated[0]["metadata"]["simulatedDroppedPackets"] == 3


def test_device_filter_does_not_mix_other_devices_or_global_fusion(
    client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    db_session.add_all(
        [
            _telemetry(1, now, device_id="esp32-001"),
            _telemetry(9, now, device_id="esp32-002"),
            FusionResultRecord(
                prediction_timestamp=now,
                overall_risk="LOW",
                overall_confidence=0.4,
                risk_score=0.2,
                risk_trend="stable",
                fusion_strategy="weighted_confidence_fusion",
                fusion_latency_ms=9.0,
                contributing_factors={},
                reasoning=[],
                recommendations=[],
                affected_modules=[],
                module_details=[],
                risk_timeline=[],
                consistency=[],
            ),
        ]
    )
    db_session.commit()

    scoped = client.get("/api/v1/sentinel-log", params={"include_telemetry": True}).json()
    assert {item["deviceId"] for item in scoped["items"] if item["deviceId"]} == {
        "esp32-001",
        "esp32-002",
    }
    # Fusion records are not device-scoped, so a device filter must not attach them.
    filtered = client.get(
        "/api/v1/sentinel-log", params={"device_id": "esp32-001", "include_telemetry": True}
    ).json()
    assert {item["deviceId"] for item in filtered["items"]} == {"esp32-001"}
    assert all(item["eventType"] != "FUSION" for item in filtered["items"])
