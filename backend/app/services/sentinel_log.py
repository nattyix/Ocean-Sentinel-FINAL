"""Aggregate existing durable records into a read-only operational timeline."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.fusion import FusionResultRecord
from app.models.hardware import HardwareCommandRecord, HardwareTelemetryRecord
from app.schemas.sentinel_log import (
    EventProvenance,
    EventSeverity,
    EventType,
    SentinelLogEvent,
    SentinelLogResponse,
    SentinelLogSummary,
)
from app.services.hardware.comm_test import comm_test

_SOURCE_LIMIT = 500
# At the physical device's normal ~0.5 Hz rate, 500 rows cover only about
# 17 minutes and cause genuine gap/recovery evidence to disappear too soon.
_TELEMETRY_SOURCE_LIMIT = 5_000


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _risk_severity(risk: str) -> EventSeverity:
    if risk in {"CRITICAL", "HIGH"}:
        return EventSeverity.CRITICAL
    if risk in {"WARNING", "MODERATE"}:
        return EventSeverity.WARNING
    return EventSeverity.INFO


def _score_severity(score: float | None) -> EventSeverity:
    if score is None:
        return EventSeverity.INFO
    if score >= 0.7:
        return EventSeverity.CRITICAL
    if score >= 0.4:
        return EventSeverity.WARNING
    return EventSeverity.INFO


def _within(timestamp: datetime, start: datetime | None, end: datetime | None) -> bool:
    timestamp = _aware(timestamp)
    return (start is None or timestamp >= _aware(start)) and (
        end is None or timestamp <= _aware(end)
    )


def _bounded(
    statement: Select[Any], timestamp_column: Any, start: datetime | None, end: datetime | None
) -> Select[Any]:
    if start is not None:
        statement = statement.where(timestamp_column >= start)
    if end is not None:
        statement = statement.where(timestamp_column <= end)
    return statement


def _fusion_events(rows: list[FusionResultRecord]) -> list[SentinelLogEvent]:
    events: list[SentinelLogEvent] = []
    for row in rows:
        relationship_id = f"fusion:{row.id}"
        for detail in row.module_details or []:
            if not detail.get("available"):
                continue
            module = str(detail.get("module", "unknown"))
            score = detail.get("risk_score")
            confidence = detail.get("confidence")
            events.append(
                SentinelLogEvent(
                    id=f"{relationship_id}:ai:{module}",
                    timestamp=_aware(row.prediction_timestamp),
                    event_type=EventType.AI_DETECTION,
                    severity=_score_severity(score),
                    provenance=EventProvenance.DERIVED,
                    title=f"{module.replace('_', ' ').title()} AI result",
                    description=str(
                        detail.get("raw_summary") or "AI module result recorded by Fusion"
                    ),
                    source=f"{module.replace('_', ' ').title()} AI",
                    status="DETECTED",
                    relationship_id=relationship_id,
                    metadata={
                        "module": module,
                        "riskScore": score,
                        "confidence": confidence,
                        "isPreliminary": bool(detail.get("is_preliminary", False)),
                        "input": "Fusion request",
                    },
                )
            )
        events.append(
            SentinelLogEvent(
                id=relationship_id,
                timestamp=_aware(row.prediction_timestamp),
                event_type=EventType.FUSION,
                severity=_risk_severity(row.overall_risk),
                provenance=EventProvenance.DERIVED,
                title="Risk assessment updated",
                description=f"Fusion assessed overall maritime risk as {row.overall_risk}",
                source="Fusion Intelligence",
                status="DETECTED",
                relationship_id=relationship_id,
                metadata={
                    "risk": row.overall_risk,
                    "confidence": row.overall_confidence,
                    "riskScore": row.risk_score,
                    "trend": row.risk_trend,
                    "strategy": row.fusion_strategy,
                    "latencyMs": row.fusion_latency_ms,
                    "affectedModules": row.affected_modules,
                    "reasoning": row.reasoning,
                    "recommendations": row.recommendations,
                },
            )
        )
    return events


def _command_events(rows: list[HardwareCommandRecord]) -> list[SentinelLogEvent]:
    events: list[SentinelLogEvent] = []
    for row in rows:
        relationship_id = f"command:{row.id}"
        simulated = row.source == "demo"
        provenance = EventProvenance.SIMULATED if simulated else EventProvenance.REAL
        display_source = (
            "Fusion Intelligence"
            if row.source == "fusion"
            else "Demo Control"
            if simulated
            else "Mission Control"
        )
        events.append(
            SentinelLogEvent(
                id=f"{relationship_id}:issued",
                timestamp=_aware(row.issued_at),
                event_type=EventType.COMMAND,
                severity=_risk_severity(row.risk_tier),
                provenance=provenance,
                title=f"{row.command} command sent",
                description=row.message,
                source=display_source,
                device_id=row.device_id,
                status="SENT",
                relationship_id=relationship_id,
                metadata={
                    "commandId": row.id,
                    "command": row.command,
                    "riskTier": row.risk_tier,
                    "commandSource": row.source,
                    "sentAt": _aware(row.issued_at).isoformat(),
                    "acknowledgedAt": _aware(row.acked_at).isoformat() if row.acked_at else None,
                    "navigationAdvisory": row.nav_advisory,
                },
            )
        )
        if row.acked_at:
            events.append(
                SentinelLogEvent(
                    id=f"{relationship_id}:acknowledged",
                    timestamp=_aware(row.acked_at),
                    event_type=EventType.ACKNOWLEDGEMENT,
                    severity=EventSeverity.INFO,
                    provenance=provenance,
                    title="Command acknowledged",
                    description=f"{row.device_id} acknowledged {row.command} command #{row.id}",
                    source=row.device_id,
                    device_id=row.device_id,
                    status="ACKNOWLEDGED",
                    relationship_id=relationship_id,
                    metadata={
                        "commandId": row.id,
                        "command": row.command,
                        "commandSource": row.source,
                        "sentAt": _aware(row.issued_at).isoformat(),
                        "acknowledgedAt": _aware(row.acked_at).isoformat(),
                    },
                )
            )
    return events


def _telemetry_events(
    rows: list[HardwareTelemetryRecord], include_routine: bool, gap_seconds_threshold: float
) -> list[SentinelLogEvent]:
    events: list[SentinelLogEvent] = []
    rows_by_device: dict[str, list[HardwareTelemetryRecord]] = {}
    for row in reversed(rows):
        rows_by_device.setdefault(row.device_id, []).append(row)

    for device_rows in rows_by_device.values():
        for index, row in enumerate(device_rows):
            previous = device_rows[index - 1] if index else None
            relationship_id = f"telemetry:{row.id}"
            if include_routine:
                events.append(
                    SentinelLogEvent(
                        id=relationship_id,
                        timestamp=_aware(row.received_at),
                        event_type=EventType.TELEMETRY,
                        severity=EventSeverity.INFO,
                        provenance=EventProvenance.REAL,
                        title="Telemetry received",
                        description=f"Packet sequence {row.sequence} accepted from {row.device_id}",
                        source=row.device_id,
                        device_id=row.device_id,
                        status="RECEIVED",
                        relationship_id=relationship_id,
                        metadata={
                            "recordId": row.id,
                            "sequence": row.sequence,
                            "uptimeS": row.uptime_s,
                            "firmwareVersion": row.firmware_version,
                            "wifiRssiDbm": row.wifi_rssi_dbm,
                            "accelerometer": row.accelerometer,
                            "gyroscope": row.gyroscope,
                            "magneticField": row.magnetic_field,
                            "sensorStatus": row.sensor_status,
                        },
                    )
                )
            if previous is None:
                continue
            gap_seconds = (_aware(row.received_at) - _aware(previous.received_at)).total_seconds()
            sequence_went_backwards = row.sequence < previous.sequence
            timestamp_went_backwards = row.timestamp_ms < previous.timestamp_ms
            uptime_reset = row.uptime_s < previous.uptime_s
            out_of_order_packet = sequence_went_backwards and timestamp_went_backwards
            restarted = uptime_reset or (sequence_went_backwards and not out_of_order_packet)
            if out_of_order_packet and not uptime_reset:
                events.append(
                    SentinelLogEvent(
                        id=f"{relationship_id}:out-of-order",
                        timestamp=_aware(row.received_at),
                        event_type=EventType.SYSTEM,
                        severity=EventSeverity.INFO,
                        provenance=EventProvenance.DERIVED,
                        title="Out-of-order telemetry receipt",
                        description=(
                            f"{row.device_id} sequence {row.sequence} arrived after "
                            f"{previous.sequence} with an older device timestamp"
                        ),
                        source=row.device_id,
                        device_id=row.device_id,
                        status="RECEIVED",
                        relationship_id=relationship_id,
                        metadata={
                            "previousSequence": previous.sequence,
                            "sequence": row.sequence,
                            "previousTimestampMs": previous.timestamp_ms,
                            "timestampMs": row.timestamp_ms,
                        },
                    )
                )
            if restarted:
                events.append(
                    SentinelLogEvent(
                        id=f"{relationship_id}:restart",
                        timestamp=_aware(row.received_at),
                        event_type=EventType.SYSTEM,
                        severity=EventSeverity.WARNING,
                        provenance=EventProvenance.DERIVED,
                        title="Device restart detected",
                        description=(
                            f"{row.device_id} uptime reset from {previous.uptime_s}s "
                            f"to {row.uptime_s}s"
                            if uptime_reset
                            else f"{row.device_id} sequence counter reset"
                        ),
                        source=row.device_id,
                        device_id=row.device_id,
                        status="RECOVERED",
                        relationship_id=relationship_id,
                        metadata={
                            "previousSequence": previous.sequence,
                            "sequence": row.sequence,
                            "previousUptimeS": previous.uptime_s,
                            "uptimeS": row.uptime_s,
                            "previousTimestampMs": previous.timestamp_ms,
                            "timestampMs": row.timestamp_ms,
                            "gapSeconds": gap_seconds,
                        },
                    )
                )
            elif gap_seconds > gap_seconds_threshold:
                missing = max(0, row.sequence - previous.sequence - 1)
                suppressed = [
                    drop
                    for drop in comm_test.drops_in_window(
                        row.device_id, _aware(previous.received_at)
                    )
                    if drop.dropped_at <= _aware(row.received_at)
                    and previous.sequence < drop.sequence < row.sequence
                ]
                events.append(
                    SentinelLogEvent(
                        id=f"{relationship_id}:recovered",
                        timestamp=_aware(row.received_at),
                        event_type=EventType.COMMUNICATION,
                        severity=EventSeverity.WARNING,
                        provenance=(
                            EventProvenance.SIMULATED if suppressed else EventProvenance.DERIVED
                        ),
                        title=(
                            "Communication test stream restored"
                            if suppressed
                            else "Telemetry receipt gap ended"
                        ),
                        description=(
                            f"Telemetry resumed after an observed {gap_seconds:.1f} second "
                            "receipt gap"
                            + (
                                f" including {len(suppressed)} packet(s) suppressed by "
                                "communication test mode"
                                if suppressed
                                else ""
                            )
                        ),
                        source=row.device_id,
                        device_id=row.device_id,
                        status="RECOVERED",
                        relationship_id=relationship_id,
                        metadata={
                            "gapSeconds": gap_seconds,
                            "missingSequences": missing,
                            "previousSequence": previous.sequence,
                            "sequence": row.sequence,
                            "simulatedDroppedPackets": (len(suppressed) if suppressed else None),
                        },
                    )
                )
            previous_health = {
                "mpu6050": previous.sensor_status.get("mpu6050"),
                "magnetometer": previous.sensor_status.get("magnetometer"),
            }
            current_health = {
                "mpu6050": row.sensor_status.get("mpu6050"),
                "magnetometer": row.sensor_status.get("magnetometer"),
            }
            if current_health != previous_health:
                unhealthy = any(value != "ok" for value in current_health.values())
                events.append(
                    SentinelLogEvent(
                        id=f"{relationship_id}:sensor-change",
                        timestamp=_aware(row.received_at),
                        event_type=EventType.SENSOR,
                        severity=EventSeverity.ERROR if unhealthy else EventSeverity.INFO,
                        provenance=EventProvenance.DERIVED,
                        title="Sensor health changed",
                        description=f"{row.device_id} reported a sensor-status transition",
                        source=row.device_id,
                        device_id=row.device_id,
                        status="FAILED" if unhealthy else "RECOVERED",
                        relationship_id=relationship_id,
                        metadata={
                            "previousStatus": previous_health,
                            "sensorStatus": current_health,
                        },
                    )
                )
    return events


def get_sentinel_log(
    db: Session,
    *,
    limit: int,
    start: datetime | None,
    end: datetime | None,
    device_id: str | None,
    event_type: EventType | None,
    severity: EventSeverity | None,
    source: str | None,
    search: str | None,
    include_telemetry: bool,
) -> SentinelLogResponse:
    telemetry_query = select(HardwareTelemetryRecord)
    if device_id:
        telemetry_query = telemetry_query.where(HardwareTelemetryRecord.device_id == device_id)
    # Keep one bounded source window so transition derivation cannot grow without limit.
    telemetry_rows = list(
        db.scalars(
            telemetry_query.order_by(HardwareTelemetryRecord.received_at.desc()).limit(
                _TELEMETRY_SOURCE_LIMIT
            )
        )
    )

    command_query = _bounded(
        select(HardwareCommandRecord), HardwareCommandRecord.issued_at, start, end
    )
    if device_id:
        command_query = command_query.where(HardwareCommandRecord.device_id == device_id)
    command_rows = list(
        db.scalars(
            command_query.order_by(HardwareCommandRecord.issued_at.desc()).limit(_SOURCE_LIMIT)
        )
    )

    fusion_query = _bounded(
        select(FusionResultRecord), FusionResultRecord.prediction_timestamp, start, end
    )
    fusion_rows = list(
        db.scalars(
            fusion_query.order_by(FusionResultRecord.prediction_timestamp.desc()).limit(
                _SOURCE_LIMIT
            )
        )
    )

    events = _telemetry_events(
        telemetry_rows,
        include_telemetry,
        get_settings().hardware_online_timeout_s,
    )
    events.extend(_command_events(command_rows))
    if device_id is None:
        events.extend(_fusion_events(fusion_rows))
    events = [event for event in events if _within(event.timestamp, start, end)]

    if event_type:
        events = [event for event in events if event.event_type == event_type]
    if severity:
        events = [event for event in events if event.severity == severity]
    if source:
        events = [event for event in events if event.source == source]
    if search:
        needle = search.casefold()
        events = [
            event
            for event in events
            if needle
            in " ".join(
                [event.title, event.description, event.source, event.device_id or ""]
            ).casefold()
        ]

    events.sort(key=lambda event: (event.timestamp, event.id), reverse=True)
    has_more = len(events) > limit
    visible = events[:limit]
    summary = SentinelLogSummary(
        events=len(events),
        critical=sum(event.severity == EventSeverity.CRITICAL for event in events),
        warnings=sum(event.severity == EventSeverity.WARNING for event in events),
        ai_detections=sum(event.event_type == EventType.AI_DETECTION for event in events),
        commands=sum(event.event_type == EventType.COMMAND for event in events),
    )
    return SentinelLogResponse(
        items=visible,
        summary=summary,
        generated_at=datetime.now(UTC),
        has_more=has_more,
        devices=sorted({event.device_id for event in events if event.device_id}),
        sources=sorted({event.source for event in events}),
    )
