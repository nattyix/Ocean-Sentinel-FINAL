"""Hardware integration endpoints — the ESP32 physical vessel prototype (Sprint 6).

Communication is plain REST over the same API prefix as everything else:

- ESP32 -> backend:  POST /hardware/telemetry (heartbeat + real sensor readings)
- backend -> ESP32:  GET  /hardware/command (polled; latest risk-driven command)
- ESP32 -> backend:  POST /hardware/command/ack
- backend -> ESP32:  GET  /hardware/status (device + sensor health)
- admin/demo:        POST /hardware/command (push an explicit risk-driven command)

In cloud deployments the endpoint is HTTPS and the three ESP32-facing routes
(telemetry, command poll, command ack) require the `X-Device-Token` header —
see `app.api.v1.dependencies.require_device_token`. The check is inert while
`DEVICE_TOKEN` is unset, which is how local development keeps working.

The ESP32 polls instead of maintaining a server-pushed channel because that is
the most failure-tolerant transport for a demo (a dropped request simply
re-polls), and it matches the REST-only architecture used everywhere else in
Ocean Sentinel. See docs/sprint6-hardware.md for the protocol write-up.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.dependencies import require_device_token
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.schemas.hardware import (
    CommandAckRequest,
    CommandOut,
    CommandRequest,
    CommTestStatus,
    HardwareStatus,
    PacketLossHistoryPoint,
    PacketLossStats,
    TelemetryAck,
    TelemetryOut,
    TelemetryRequest,
)
from app.services.hardware import service
from app.services.hardware.comm_test import comm_test, snapshot_to_status

router = APIRouter(prefix="/hardware", tags=["hardware"])


@router.post(
    "/telemetry",
    response_model=TelemetryAck,
    status_code=201,
    summary="ESP32 pushes sensor telemetry (heartbeat)",
)
def post_telemetry(
    payload: TelemetryRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_device_token),
) -> TelemetryAck:
    return service.record_telemetry(db, payload)


@router.get(
    "/telemetry", response_model=list[TelemetryOut], summary="Recent telemetry for a device"
)
def get_telemetry(
    device_id: str,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[TelemetryOut]:
    return service.get_recent_telemetry(db, device_id, limit=limit)


@router.get("/status", response_model=HardwareStatus, summary="Device + sensor health")
def get_status(device_id: str, db: Session = Depends(get_db)) -> HardwareStatus:
    settings = get_settings()
    return service.get_device_status(
        db, device_id, online_timeout_s=settings.hardware_online_timeout_s
    )


@router.post(
    "/command",
    response_model=CommandOut,
    status_code=201,
    summary="Create a risk-driven hardware alert command",
)
def post_command(request: CommandRequest, db: Session = Depends(get_db)) -> CommandOut:
    return service.create_command(db, request)


@router.get("/command", response_model=CommandOut, summary="Latest command for the ESP32 to apply")
def get_command(
    device_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(require_device_token),
) -> CommandOut:
    command = service.get_latest_command(db, device_id)
    if command is None:
        raise NotFoundError(f"No commands issued for device {device_id!r} yet.")
    return command


@router.get("/command/{command_id}", response_model=CommandOut, summary="Fetch one command by id")
def get_command_by_id(device_id: str, command_id: int, db: Session = Depends(get_db)) -> CommandOut:
    command = service.get_command(db, device_id, command_id)
    if command is None:
        raise NotFoundError(f"No command {command_id} for device {device_id!r}.")
    return command


@router.post(
    "/command/ack",
    response_model=CommandOut,
    summary="ESP32 confirms it applied a command",
)
def ack_command(
    payload: CommandAckRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_device_token),
) -> CommandOut:
    command = service.ack_command(db, payload)
    if command is None:
        raise NotFoundError(f"No command {payload.command_id} for device {payload.device_id!r}.")
    return command


@router.get("/commands", response_model=list[CommandOut], summary="Recent command history")
def command_history(
    device_id: str,
    limit: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[CommandOut]:
    return service.list_command_history(db, device_id, limit=limit)


@router.get(
    "/packet-loss",
    response_model=PacketLossStats,
    summary="Real-time packet-loss statistics from ESP32 telemetry sequence gaps",
)
def get_packet_loss(
    device_id: str,
    window: float = Query(default=60.0, ge=1.0, le=3_600.0),
    db: Session = Depends(get_db),
) -> PacketLossStats:
    settings = get_settings()
    return service.get_packet_loss_stats(
        db, device_id, window_s=window, online_timeout_s=settings.hardware_online_timeout_s
    )


@router.get(
    "/packet-loss/history",
    response_model=list[PacketLossHistoryPoint],
    summary="Time-bucketed packet-loss history for the live graph",
)
def get_packet_loss_history(
    device_id: str,
    window: float = Query(default=300.0, ge=1.0, le=3_600.0),
    bucket: float = Query(default=10.0, ge=1.0, le=3_600.0),
    db: Session = Depends(get_db),
) -> list[PacketLossHistoryPoint]:
    if bucket > window:
        raise HTTPException(status_code=422, detail="bucket must not exceed window")
    if window / bucket > 600:
        raise HTTPException(status_code=422, detail="window may contain at most 600 buckets")
    return service.get_packet_loss_history(db, device_id, window_s=window, bucket_s=bucket)


# --- communication-loss simulation (TEST MODE) --------------------------------
#
# Dashboard-driven drill: injects a controlled telemetry-channel failure at
# the ingestion boundary (see app/services/hardware/comm_test.py). The ESP32,
# its Wi-Fi and all real hardware stay untouched; only delivery to the
# receiving pipeline is suppressed so the existing loss detection reacts.


@router.post(
    "/comm-test/start",
    response_model=CommTestStatus,
    summary="TEST MODE: start simulated communication loss",
)
def start_comm_test(device_id: str | None = None) -> CommTestStatus:
    target = device_id or get_settings().default_hardware_device_id
    return CommTestStatus(**snapshot_to_status(comm_test.start(target)))


@router.post(
    "/comm-test/stop",
    response_model=CommTestStatus,
    summary="TEST MODE: stop the simulation and restore live telemetry",
)
def stop_comm_test() -> CommTestStatus:
    return CommTestStatus(**snapshot_to_status(comm_test.stop()))


@router.get(
    "/comm-test/status",
    response_model=CommTestStatus,
    summary="TEST MODE: current simulation state",
)
def comm_test_status() -> CommTestStatus:
    return CommTestStatus(**snapshot_to_status(comm_test.status()))
