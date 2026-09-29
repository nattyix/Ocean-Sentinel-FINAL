"""Regression tests for the telemetry -> fusion trigger.

Covers the worker's contract: it runs the existing fusion service on features
derived from real packets, and it never invents data, duplicates records, or
keeps running off stale packets.

The current honest outcome for this device is that no trained engine's feature
vector is satisfiable, so the worker writes nothing. Several tests therefore
assert the *refusal* path in detail, and the "does infer" path is covered by
patching in a satisfiable feature vector — proving the pipeline itself is wired
correctly and would persist the moment a valid source appears.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.models.fusion import FusionResultRecord
from app.models.hardware import HardwareCommandRecord, HardwareTelemetryRecord
from app.services.fusion import auto_inference, history
from app.services.fusion.auto_inference import TelemetryInferenceWorker
from app.services.fusion.telemetry_features import build_features


def _insert_packet(
    db: Session,
    *,
    device_id: str = "esp32-001",
    sequence: int = 1,
    received_at: datetime | None = None,
    rssi: int | None = -58,
) -> HardwareTelemetryRecord:
    """Persist one telemetry row the same way the ingest endpoint does."""
    now = received_at or datetime.now(UTC)
    record = HardwareTelemetryRecord(
        device_id=device_id,
        received_at=now,
        sequence=sequence,
        timestamp_ms=1_700_000_000_000 + sequence * 2000,
        firmware_version="1.0.0",
        uptime_s=sequence * 2,
        wifi_rssi_dbm=rssi,
        accelerometer={"x": 0.1, "y": -0.2, "z": 9.81},
        gyroscope={"x": 0.5, "y": 0.0, "z": -0.3},
        magnetic_field={"x": 48.2, "y": 1.1, "z": -12.4},
        sensor_status={
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "QMC5883L",
        },
        device_status="online",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _seed_stream(db: Session, count: int = 6) -> list[HardwareTelemetryRecord]:
    """A short burst of packets at the firmware's 2 s cadence."""
    base = datetime.now(UTC) - timedelta(seconds=2 * count)
    return [
        _insert_packet(
            db,
            sequence=count - i,
            received_at=base + timedelta(seconds=2 * i),
        )
        for i in range(count)
    ]


def _worker(db: Session, **overrides: Any) -> TelemetryInferenceWorker:
    defaults: dict[str, Any] = {
        # driven manually; no background thread
        "auto_inference_enabled": False,
        "auto_inference_min_interval_s": 0,
    }
    defaults.update(overrides)
    return TelemetryInferenceWorker(
        sessionmaker(bind=db.get_bind()), Settings(**defaults)
    )


def _satisfiable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend a valid in-domain source exists, to exercise the persist path."""
    from app.services.fusion.telemetry_features import TelemetryFeatures

    def fake_build(db: Session, device_id: str) -> TelemetryFeatures:
        return TelemetryFeatures(
            communication={
                "latency_ms": 455.0,
                "packet_loss_pct": 0.0,
                "signal_strength_dbm": -85.0,
                "dropout_duration_s": 0.0,
                "reliability_score": 0.9,
                "rolling_dropout_rate": 0.0,
            }
        )

    monkeypatch.setattr(auto_inference, "build_features", fake_build)


# --- feature mapping: what is real, and what is refused -------------------


def test_real_measurements_are_surfaced_as_observations(db_session: Session) -> None:
    """What the device genuinely reports must be visible and labelled."""
    _seed_stream(db_session)
    features = build_features(db_session, "esp32-001")

    observed = features.observations
    assert observed["packetCount"] == 6
    assert observed["latestSequence"] == 1
    assert observed["wifiRssiDbmLatest"] == -58.0
    assert observed["packetLossPct"] == pytest.approx(0.0)
    assert observed["packetsSent"] == 6
    # The 2 s publish cadence is measured, but named as cadence so it is never
    # silently promoted to "latency".
    assert observed["observedPublishCadenceMs"] == pytest.approx(2000.0, abs=50)
    assert observed["longestGapSeconds"] == pytest.approx(0.0)


def test_no_engine_is_fed_a_fabricated_vector(db_session: Session) -> None:
    """The headline guarantee: nothing is invented for any engine."""
    _seed_stream(db_session)
    features = build_features(db_session, "esp32-001")

    assert features.wave is None
    assert features.geomagnetic is None
    assert features.communication is None
    assert features.available_modules == []


def test_unavailable_reasons_name_the_specific_missing_input(
    db_session: Session,
) -> None:
    _seed_stream(db_session)
    reasons = build_features(db_session, "esp32-001").reasons

    assert "barometer" in reasons["wave"]
    assert "kp_index" in reasons["geomagnetic"]
    # Communication is refused for a measurable, checkable reason.
    assert "cadence" in reasons["communication"]
    assert "uptime" in reasons["communication"]
    assert "satellite" in reasons["communication"]


def test_no_telemetry_reports_all_modules_unavailable(db_session: Session) -> None:
    features = build_features(db_session, "esp32-999")
    assert features.available_modules == []
    assert features.observations == {}
    assert all("no telemetry" in reason for reason in features.reasons.values())


def test_sequence_reset_after_restart_is_not_counted_as_loss(
    db_session: Session,
) -> None:
    """A rebooted device restarts its counter at 1; that is not a loss burst."""
    _seed_stream(db_session, count=6)
    _insert_packet(db_session, sequence=1)

    observed = build_features(db_session, "esp32-001").observations
    assert observed["sequenceGapsInWindow"] == 0
    assert observed["longestGapSeconds"] == pytest.approx(0.0)


# --- worker behaviour -----------------------------------------------------


def test_worker_writes_nothing_when_no_engine_is_satisfiable(
    db_session: Session,
) -> None:
    """Prefer no record over a fabricated one — even for a live device."""
    _seed_stream(db_session)

    assert _worker(db_session).tick() is None
    assert db_session.query(FusionResultRecord).count() == 0


def test_valid_source_produces_a_persisted_fusion_record(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_stream(db_session)
    _satisfiable(monkeypatch)

    record = _worker(db_session).tick()

    assert record is not None
    assert record.source_telemetry_id is not None
    modules = {m["module"]: m for m in record.module_details}
    assert modules["communication"]["available"] is True
    assert modules["wave"]["available"] is False
    assert modules["geomagnetic"]["available"] is False
    assert modules["cv"]["available"] is False


def test_second_tick_does_not_duplicate_a_record(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_stream(db_session)
    _satisfiable(monkeypatch)
    worker = _worker(db_session)

    assert worker.tick() is not None
    assert worker.tick() is None
    assert db_session.query(FusionResultRecord).count() == 1


def test_restart_does_not_reprocess_an_already_inferred_packet(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fresh worker instance (i.e. a backend restart) must not duplicate."""
    _seed_stream(db_session)
    _satisfiable(monkeypatch)

    assert _worker(db_session).tick() is not None
    assert _worker(db_session).tick() is None  # simulates the restart
    assert db_session.query(FusionResultRecord).count() == 1


def test_new_packets_after_the_interval_produce_a_new_record(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_stream(db_session)
    _satisfiable(monkeypatch)
    worker = _worker(db_session)
    assert worker.tick() is not None

    _insert_packet(db_session, sequence=500)
    assert worker.tick() is not None
    assert db_session.query(FusionResultRecord).count() == 2


def test_min_interval_throttles_bursts(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_stream(db_session)
    _satisfiable(monkeypatch)
    worker = _worker(db_session, auto_inference_min_interval_s=3600)

    assert worker.tick() is not None
    _insert_packet(db_session, sequence=501)
    assert worker.tick() is None  # inside the throttle window


def test_stale_disconnected_device_is_not_inferred(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A device that went quiet must not keep driving inference."""
    _satisfiable(monkeypatch)
    old = datetime.now(UTC) - timedelta(minutes=30)
    for i in range(6):
        _insert_packet(
            db_session, sequence=6 - i, received_at=old + timedelta(seconds=2 * i)
        )

    assert _worker(db_session).tick() is None
    assert db_session.query(FusionResultRecord).count() == 0


def test_jitter_within_tolerance_still_infers(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A brief publish gap must not silence inference.

    The UI's 5 s online badge is not the inference gate; a link that hiccuped
    for a few seconds is still worth assessing.
    """
    _satisfiable(monkeypatch)
    base = datetime.now(UTC) - timedelta(seconds=8)
    for i in range(6):
        _insert_packet(
            db_session, sequence=6 - i, received_at=base + timedelta(seconds=2 * i)
        )

    worker = _worker(db_session, auto_inference_stale_after_s=15.0)
    assert worker.tick() is not None


def test_worker_does_not_dispatch_hardware_commands(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement: inferring must not start actuating hardware on a timer."""
    _seed_stream(db_session)
    _satisfiable(monkeypatch)

    assert _worker(db_session).tick() is not None
    assert db_session.query(HardwareCommandRecord).count() == 0


def test_persisted_record_is_visible_through_the_existing_api(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The worker must land in the store the existing API already reads."""
    _seed_stream(db_session)
    _satisfiable(monkeypatch)
    _worker(db_session).tick()

    latest = history.get_latest(db_session)
    assert latest is not None
    assert latest.source_telemetry_id is not None
    assert history.get_by_source_telemetry(db_session, latest.source_telemetry_id) is latest


def test_worker_start_is_a_noop_when_disabled(db_session: Session) -> None:
    settings = Settings(auto_inference_enabled=False)
    worker = TelemetryInferenceWorker(sessionmaker(bind=db_session.get_bind()), settings)
    worker.start()  # must not raise or spawn a thread
    worker.stop()


# --- diagnostic endpoint ---------------------------------------------------


def test_telemetry_features_endpoint_reports_the_gap(
    client: TestClient, db_session: Session
) -> None:
    """The diagnostic must show both what is measured and what is refused."""
    _seed_stream(db_session)
    response = client.get("/api/v1/fusion/telemetry-features")

    assert response.status_code == 200
    body = response.json()
    assert body["availableModules"] == []
    assert body["wave"] is None
    assert body["geomagnetic"] is None
    assert body["communication"] is None
    assert "kp_index" in body["unavailableReasons"]["geomagnetic"]
    # Measured facts are still reported.
    assert body["observed"]["packetCount"] == 6
    assert body["observed"]["wifiRssiDbmLatest"] == -58.0
    assert body["recentPacketCount"] == 6


def test_telemetry_features_endpoint_does_not_infer(
    client: TestClient, db_session: Session
) -> None:
    """Reading the diagnostic must have no side effects."""
    _seed_stream(db_session)
    assert client.get("/api/v1/fusion/telemetry-features").status_code == 200
    assert db_session.query(FusionResultRecord).count() == 0
    assert db_session.query(HardwareCommandRecord).count() == 0
