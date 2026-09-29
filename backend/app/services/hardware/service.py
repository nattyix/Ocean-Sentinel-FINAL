"""Hardware integration service — persistence + read paths for the ESP32.

Kept thin and DB-focused: telemetry recording with duplicate protection,
device status computation (online is *derived* from last_seen vs a timeout,
never trusted from the device), and command lifecycle (create / latest /
acknowledge). The risk->command mapping itself lives in alerting.py.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.hardware import HardwareCommandRecord, HardwareTelemetryRecord
from app.schemas.fusion import MaritimeRisk
from app.schemas.hardware import (
    CommandAckRequest,
    CommandOut,
    CommandRequest,
    HardwareStatus,
    NavigationAdvisoryIn,
    PacketLossHistoryPoint,
    PacketLossStats,
    TelemetryAck,
    TelemetryOut,
    TelemetryRequest,
)
from app.services.hardware.alerting import command_for_risk, command_message
from app.services.hardware.comm_test import DroppedPacket, comm_test

# Telemetry is considered "live" if a heartbeat was received within this window.
# Exposed via Settings (env: HARDWARE_ONLINE_TIMEOUT_S) but kept here as a
# sane default for callers that don't have settings handy.
# ESP32 sends every 2 s → 5 s timeout detects loss within ~3 telemetry cycles.
DEFAULT_ONLINE_TIMEOUT_S = 5.0
logger = get_logger(__name__)


def _as_utc_aware(value: datetime) -> datetime:
    """SQLite drops tzinfo on write (it has no timezone type), so a stored
    DateTime(timezone=True) round-trips as naive. Normalize to aware-UTC for
    subtraction against ``datetime.now(UTC)`` — Postgres is unaffected."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


# --- conversion helpers -----------------------------------------------------


def _to_telemetry_out(record: HardwareTelemetryRecord) -> TelemetryOut:
    return TelemetryOut(
        id=record.id,
        device_id=record.device_id,
        received_at=record.received_at,
        timestamp_ms=record.timestamp_ms,
        sequence=record.sequence,
        firmware_version=record.firmware_version,
        uptime_s=record.uptime_s,
        wifi_rssi_dbm=record.wifi_rssi_dbm,
        accelerometer=record.accelerometer,
        gyroscope=record.gyroscope,
        magnetic_field=record.magnetic_field,
        sensor_status=record.sensor_status,
    )


def _to_command_out(record: HardwareCommandRecord) -> CommandOut:
    nav = None
    if record.nav_advisory is not None:
        nav = NavigationAdvisoryIn(**record.nav_advisory)
    return CommandOut(
        command_id=record.id,
        device_id=record.device_id,
        command=record.command,
        risk_tier=MaritimeRisk(record.risk_tier),
        message=record.message,
        source=record.source,
        nav_advisory=nav,
        issued_at=record.issued_at,
        acked_at=record.acked_at,
    )


# --- telemetry --------------------------------------------------------------


def record_telemetry(db: Session, payload: TelemetryRequest) -> TelemetryAck:
    """Store one heartbeat, de-duplicating on (device_id, sequence).

    The ESP32 re-POSTs its window after a failed request; without this check a
    retry would be counted as a fresh reading and corrupt last_seen-derived
    uptime/metrics. Returns status=duplicate when the pair already exists.

    TEST MODE (communication-loss simulation): while active, telemetry for the
    target device is acknowledged but intentionally NOT persisted — the
    injection boundary of the simulated channel failure. The ESP32 itself is
    untouched; the receiving pipeline simply stops seeing packets, and the
    existing loss detection below reacts naturally.
    """
    if comm_test.is_blocking(payload.device_id):
        comm_test.record_drop(payload.device_id, payload.sequence)
        return TelemetryAck(
            device_id=payload.device_id, status="simulated_drop", received_at=datetime.now(UTC)
        )

    latest = db.execute(
        select(HardwareTelemetryRecord)
        .where(HardwareTelemetryRecord.device_id == payload.device_id)
        .order_by(HardwareTelemetryRecord.received_at.desc(), HardwareTelemetryRecord.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    existing = db.execute(
        select(HardwareTelemetryRecord.id).where(
            HardwareTelemetryRecord.device_id == payload.device_id,
            HardwareTelemetryRecord.sequence == payload.sequence,
            HardwareTelemetryRecord.timestamp_ms == payload.timestamp_ms,
        )
    ).scalar_one_or_none()

    if existing is not None:
        return TelemetryAck(
            device_id=payload.device_id, status="duplicate", received_at=datetime.now(UTC)
        )

    if latest is not None:
        if payload.sequence < latest.sequence:
            logger.warning(
                "Telemetry sequence reset for device=%s previous=%s current=%s",
                payload.device_id,
                latest.sequence,
                payload.sequence,
            )
        current_health = payload.sensor_status.model_dump()
        if latest.sensor_status != current_health:
            logger.info(
                "Sensor health changed for device=%s previous=%s current=%s",
                payload.device_id,
                latest.sensor_status,
                current_health,
            )

    now = datetime.now(UTC)
    record = HardwareTelemetryRecord(
        device_id=payload.device_id,
        received_at=now,
        sequence=payload.sequence,
        timestamp_ms=payload.timestamp_ms,
        firmware_version=payload.firmware_version,
        uptime_s=payload.uptime_s,
        wifi_rssi_dbm=payload.wifi_rssi_dbm,
        accelerometer=payload.accelerometer.model_dump(),
        gyroscope=payload.gyroscope.model_dump(),
        magnetic_field=payload.magnetic_field.model_dump(),
        sensor_status=payload.sensor_status.model_dump(),
        device_status=payload.device_status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return TelemetryAck(device_id=payload.device_id, status="accepted", received_at=now)


def get_device_status(
    db: Session, device_id: str, online_timeout_s: float = DEFAULT_ONLINE_TIMEOUT_S
) -> HardwareStatus:
    """Latest telemetry + presence for one device. Online is derived from
    recency of last_seen, never claimed by the device itself."""
    latest = db.execute(
        select(HardwareTelemetryRecord)
        .where(HardwareTelemetryRecord.device_id == device_id)
        .order_by(HardwareTelemetryRecord.received_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    current_command = get_latest_command(db, device_id)

    if latest is None:
        return HardwareStatus(
            device_id=device_id, online=False, last_seen=None, current_command=current_command
        )

    seconds_since = (datetime.now(UTC) - _as_utc_aware(latest.received_at)).total_seconds()
    online = seconds_since <= online_timeout_s
    return HardwareStatus(
        device_id=device_id,
        online=online,
        last_seen=latest.received_at,
        seconds_since_last_seen=seconds_since,
        last_telemetry=_to_telemetry_out(latest),
        current_command=current_command,
    )


def get_recent_telemetry(db: Session, device_id: str, limit: int = 50) -> list[TelemetryOut]:
    records = db.execute(
        select(HardwareTelemetryRecord)
        .where(HardwareTelemetryRecord.device_id == device_id)
        .order_by(HardwareTelemetryRecord.received_at.desc())
        .limit(limit)
    ).scalars()
    return [_to_telemetry_out(r) for r in records]


# --- commands ---------------------------------------------------------------


def get_latest_command(db: Session, device_id: str) -> CommandOut | None:
    record = db.execute(
        select(HardwareCommandRecord)
        .where(HardwareCommandRecord.device_id == device_id)
        .order_by(HardwareCommandRecord.issued_at.desc(), HardwareCommandRecord.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return _to_command_out(record) if record is not None else None


def get_command(db: Session, device_id: str, command_id: int) -> CommandOut | None:
    record = db.execute(
        select(HardwareCommandRecord).where(
            HardwareCommandRecord.device_id == device_id,
            HardwareCommandRecord.id == command_id,
        )
    ).scalar_one_or_none()
    return _to_command_out(record) if record is not None else None


def create_command(
    db: Session,
    request: CommandRequest,
    *,
    now: datetime | None = None,
) -> CommandOut:
    """Persist a risk-driven alert command. The command string is always
    derived from the provided Fusion tier via alerting.command_for_risk."""
    command = command_for_risk(request.risk_tier)
    record = HardwareCommandRecord(
        device_id=request.device_id,
        issued_at=now or datetime.now(UTC),
        command=command.value,
        risk_tier=request.risk_tier.value,
        source=request.source,
        message=command_message(command, request.risk_tier, request.source),
        nav_advisory=request.nav_advisory.model_dump() if request.nav_advisory else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    command_out = _to_command_out(record)
    logger.info(
        "Hardware command created device=%s command_id=%s command=%s risk=%s source=%s",
        command_out.device_id,
        command_out.command_id,
        command_out.command.value,
        command_out.risk_tier.value,
        command_out.source,
    )
    return command_out


def dispatch_for_fusion_result(db: Session, result: CommandRequest) -> CommandOut:
    """Convenience wrapper so the fusion endpoint can push the real result
    straight into the hardware pipeline with one call."""
    return create_command(db, result)


def ack_command(db: Session, request: CommandAckRequest) -> CommandOut | None:
    """Mark a command as applied by the ESP32 (idempotent — safe to ACK twice)."""
    record = db.execute(
        select(HardwareCommandRecord).where(
            HardwareCommandRecord.device_id == request.device_id,
            HardwareCommandRecord.id == request.command_id,
        )
    ).scalar_one_or_none()
    if record is None:
        return None
    if record.acked_at is None:
        record.acked_at = datetime.now(UTC)
        db.commit()
        db.refresh(record)
        logger.info(
            "Hardware command acknowledged device=%s command_id=%s",
            request.device_id,
            request.command_id,
        )
    return _to_command_out(record)


def list_command_history(db: Session, device_id: str, limit: int = 20) -> list[CommandOut]:
    records = db.execute(
        select(HardwareCommandRecord)
        .where(HardwareCommandRecord.device_id == device_id)
        .order_by(HardwareCommandRecord.issued_at.desc())
        .limit(limit)
    ).scalars()
    return [_to_command_out(r) for r in records]


# --- packet loss -------------------------------------------------------------


def get_packet_loss_stats(
    db: Session,
    device_id: str,
    window_s: float = 60.0,
    online_timeout_s: float = DEFAULT_ONLINE_TIMEOUT_S,
) -> PacketLossStats:
    """Calculate real packet loss from sequence-number gaps within a time window.

    The ESP32 now increments its sequence counter before each send attempt,
    so every attempt (successful or not) gets a unique ID.  Missing sequence
    numbers between min and max represent genuinely lost packets.

    TEST MODE: sequences suppressed by the communication-loss simulation are
    merged into the same gap math — they were genuinely sent by the device
    and genuinely not received by the persistence layer.
    """
    cutoff = datetime.now(UTC) - timedelta(seconds=window_s)

    records = (
        db.execute(
            select(HardwareTelemetryRecord)
            .where(
                HardwareTelemetryRecord.device_id == device_id,
                HardwareTelemetryRecord.received_at >= cutoff,
            )
            .order_by(HardwareTelemetryRecord.sequence.asc())
        )
        .scalars()
        .all()
    )

    last_seen_record = db.execute(
        select(HardwareTelemetryRecord)
        .where(HardwareTelemetryRecord.device_id == device_id)
        .order_by(HardwareTelemetryRecord.received_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    is_connected = False
    last_seen = None
    if last_seen_record is not None:
        last_seen = last_seen_record.received_at
        seconds_since = (datetime.now(UTC) - _as_utc_aware(last_seen)).total_seconds()
        is_connected = seconds_since <= online_timeout_s

    # TEST MODE: packets suppressed at the ingestion boundary are genuine
    # sent-but-not-received attempts, so they participate in the same
    # sequence-gap math as any other loss (nothing here is fabricated — the
    # drop log only records sequences that actually arrived at the API and
    # were not delivered).
    drops = comm_test.drops_in_window(device_id, cutoff)
    received_seqs = {r.sequence for r in records}
    observed_seqs = received_seqs | {d.sequence for d in drops}

    if not observed_seqs:
        return PacketLossStats(
            device_id=device_id,
            window_s=window_s,
            packets_sent=0,
            packets_received=0,
            packets_lost=0,
            packet_loss_pct=100.0 if not is_connected else 0.0,
            min_sequence=None,
            max_sequence=None,
            is_connected=is_connected,
            last_seen=last_seen,
        )

    min_seq = min(observed_seqs)
    max_seq = max(observed_seqs)
    packets_sent, packets_received, packets_lost, packet_loss_pct = _gap_stats_from_sequences(
        received_seqs, observed_seqs
    )

    return PacketLossStats(
        device_id=device_id,
        window_s=window_s,
        packets_sent=packets_sent,
        packets_received=packets_received,
        packets_lost=packets_lost,
        packet_loss_pct=round(packet_loss_pct, 2),
        min_sequence=min_seq,
        max_sequence=max_seq,
        is_connected=is_connected,
        last_seen=last_seen,
    )


def _gap_stats_from_sequences(
    received_seqs: set[int], observed_seqs: set[int]
) -> tuple[int, int, int, float]:
    """Shared sequence-gap math: (sent, received, lost, loss_pct).

    ``observed_seqs`` is the full range the device attempted (received plus
    any sent-but-not-delivered sequences); ``received_seqs`` is what actually
    made it into the persistence layer.
    """
    min_seq = min(observed_seqs)
    max_seq = max(observed_seqs)
    packets_received = len(received_seqs)
    packets_sent = max_seq - min_seq + 1
    packets_lost = max(0, packets_sent - packets_received)
    packet_loss_pct = (packets_lost / packets_sent * 100.0) if packets_sent > 0 else 0.0
    return packets_sent, packets_received, packets_lost, packet_loss_pct


def get_packet_loss_history(
    db: Session,
    device_id: str,
    window_s: float = 300.0,
    bucket_s: float = 10.0,
) -> list[PacketLossHistoryPoint]:
    """Return a time-bucketed packet-loss history for the live graph.

    Each bucket covers ``bucket_s`` seconds.  Within each bucket the same
    sequence-gap logic as ``get_packet_loss_stats`` is applied.
    """
    import math

    now = datetime.now(UTC)
    start = now - timedelta(seconds=window_s)
    num_buckets = max(1, int(math.ceil(window_s / bucket_s)))

    # TEST MODE drops participate in their bucket exactly like received
    # records participate via sequence gaps (see get_packet_loss_stats).
    drops = comm_test.drops_in_window(device_id, start)

    history: list[PacketLossHistoryPoint] = []

    for i in range(num_buckets):
        bucket_start = start + timedelta(seconds=i * bucket_s)
        bucket_end = bucket_start + timedelta(seconds=bucket_s)

        records = (
            db.execute(
                select(HardwareTelemetryRecord)
                .where(
                    HardwareTelemetryRecord.device_id == device_id,
                    HardwareTelemetryRecord.received_at >= bucket_start,
                    HardwareTelemetryRecord.received_at < bucket_end,
                )
                .order_by(HardwareTelemetryRecord.sequence.asc())
            )
            .scalars()
            .all()
        )

        received_seqs = {r.sequence for r in records}
        dropped_seqs: set[int] = {
            d.sequence for d in drops if _drop_in_bucket(d, bucket_start, bucket_end)
        }
        observed_seqs = received_seqs | dropped_seqs

        if not observed_seqs:
            continue

        packets_sent, packets_received, packets_lost, packet_loss_pct = _gap_stats_from_sequences(
            received_seqs, observed_seqs
        )

        history.append(
            PacketLossHistoryPoint(
                timestamp=bucket_end,
                packet_loss_pct=round(packet_loss_pct, 2),
                packets_sent=packets_sent,
                packets_received=packets_received,
                packets_lost=packets_lost,
            )
        )

    return history


def _drop_in_bucket(drop: DroppedPacket, bucket_start: datetime, bucket_end: datetime) -> bool:
    return bucket_start <= drop.dropped_at < bucket_end
