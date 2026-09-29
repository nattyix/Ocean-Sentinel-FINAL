"""Hardware integration schemas — the physical vessel prototype (Sprint 6).

These define the contract between the ESP32 edge controller and the Ocean
Sentinel backend:

- POST /hardware/telemetry — ESP32 pushes real sensor readings + heartbeat.
- GET  /hardware/status    — dashboard reads device presence, sensor health,
                             last seen, and the currently active command.
- POST /hardware/command   — a risk-driven hardware alert command is created
                             from an existing Fusion Engine result.
- GET  /hardware/command   — ESP32 polls for the latest pending command.
- POST /hardware/command/ack — ESP32 confirms it applied a command.

Honesty constraints (Sprint 6 brief): the MPU-6050 measures vessel motion, it
does not detect rogue waves; the magnetometer measures the local magnetic
field, it does not reproduce large-scale geomagnetic storms. Everything in
this module is labelled as physical vessel telemetry, never as direct
phenomenon detection.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.fusion import MaritimeRisk


class HardwareCommand(StrEnum):
    """Three-state physical alert level, driven by the Fusion Engine.

    SAFE    -> green LED
    WARNING -> yellow LED          (Fusion MODERATE)
    CRITICAL -> red LED + buzzer   (Fusion HIGH or CRITICAL)
    """

    SAFE = "SAFE"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Vector3(BaseModel):
    """A single 3-axis reading. Units are defined by the parent schema."""

    x: float = Field(ge=-1_000_000, le=1_000_000)
    y: float = Field(ge=-1_000_000, le=1_000_000)
    z: float = Field(ge=-1_000_000, le=1_000_000)


class SensorHealth(BaseModel):
    """Per-sensor presence as reported by the ESP32 (honest: it can be
    'unavailable' when the I2C bus fails or the sensor is unplugged)."""

    mpu6050: Literal["ok", "unavailable", "initializing"] = "unavailable"
    magnetometer: Literal["ok", "unavailable", "initializing"] = "unavailable"
    magnetometer_model: str = Field(
        default="", description="Detected magnetometer IC, e.g. HMC5883L"
    )


class TelemetryRequest(BaseModel):
    """Payload POSTed by the ESP32 on every heartbeat interval.

    Units (agreed with firmware/docs/sprint6-hardware.md):
    - accelerometer: m/s^2
    - gyroscope:     degrees/second
    - magnetic_field: microtesla (uT)
    """

    device_id: str = Field(min_length=1, max_length=64)
    sequence: int = Field(
        ge=0, description="Per-boot monotonically increasing counter, used to deduplicate retries"
    )
    timestamp_ms: int = Field(ge=0, description="ESP32 millis() at capture time")
    firmware_version: str = Field(default="0.0.0", max_length=32)
    uptime_s: int = Field(ge=0)
    wifi_rssi_dbm: int | None = Field(default=None, ge=-127, le=0)
    accelerometer: Vector3
    gyroscope: Vector3
    magnetic_field: Vector3
    sensor_status: SensorHealth
    device_status: Literal["online"] = "online"


class TelemetryOut(BaseModel):
    """Telemetry row as stored/returned by the backend."""

    id: int
    device_id: str = Field(serialization_alias="deviceId")
    received_at: datetime = Field(serialization_alias="receivedAt")
    timestamp_ms: int = Field(serialization_alias="timestampMs")
    sequence: int
    firmware_version: str = Field(serialization_alias="firmwareVersion")
    uptime_s: int = Field(serialization_alias="uptimeS")
    wifi_rssi_dbm: int | None = Field(
        default=None, ge=-127, le=0, serialization_alias="wifiRssiDbm"
    )
    accelerometer: Vector3
    gyroscope: Vector3
    magnetic_field: Vector3 = Field(serialization_alias="magneticField")
    sensor_status: SensorHealth = Field(serialization_alias="sensorStatus")

    model_config = {"populate_by_name": True}


class TelemetryAck(BaseModel):
    """Response to a telemetry POST — duplicate protection is explicit so the
    ESP32 can tell a dropped-and-retried heartbeat from a fresh one.

    ``simulated_drop`` is returned by the Communication TEST MODE (see
    app/services/hardware/comm_test.py): the packet was received at the API
    boundary but intentionally not delivered to the persistence layer. The
    ESP32 treats it like any success (no retry), exactly as it would when a
    real network silently swallows a packet."""

    device_id: str = Field(serialization_alias="deviceId")
    status: Literal["accepted", "duplicate", "simulated_drop"]
    received_at: datetime = Field(serialization_alias="receivedAt")

    model_config = {"populate_by_name": True}


class CommTestStatus(BaseModel):
    """State of the communication-loss simulation (TEST MODE).

    Exposed so the dashboard can show whether the link failure currently on
    display is an injected drill or a genuine hardware/network problem."""

    active: bool
    device_id: str | None = Field(default=None, serialization_alias="deviceId")
    started_at: datetime | None = Field(default=None, serialization_alias="startedAt")
    dropped_packets: int = Field(
        default=0,
        serialization_alias="droppedPackets",
        description="Telemetry packets observed at the ingestion boundary but not delivered",
    )
    last_dropped_sequence: int | None = Field(
        default=None, serialization_alias="lastDroppedSequence"
    )

    model_config = {"populate_by_name": True}


class NavigationAdvisoryIn(BaseModel):
    """A navigation advisory snapshot attached to a hardware command.

    Represents deterministic geometry (route vs hazard-zone intersection),
    never an AI prediction — see app/services/navigation/advisory.py.
    """

    course_clear: bool
    hazard_detected: bool
    message: str = ""
    recommended_heading_deg: float | None = None
    course_alteration_deg: float | None = None
    alteration_direction: Literal["starboard", "port", "none"] | None = None
    distance_to_hazard_km: float | None = None


class CommandRequest(BaseModel):
    """Creates a hardware command from an existing risk tier. The mapping
    risk -> command lives in app/services/hardware/alerting.py, so callers
    never fabricate LED states — they name the Fusion tier and the command
    follows from the single source of truth."""

    device_id: str = Field(min_length=1, max_length=64)
    risk_tier: MaritimeRisk
    source: Literal["fusion", "manual", "demo"] = "manual"
    nav_advisory: NavigationAdvisoryIn | None = None


class CommandOut(BaseModel):
    """A hardware alert command as served to the ESP32 and the dashboard."""

    command_id: int = Field(serialization_alias="commandId")
    device_id: str = Field(serialization_alias="deviceId")
    command: HardwareCommand
    risk_tier: MaritimeRisk = Field(serialization_alias="riskTier")
    message: str
    source: str
    nav_advisory: NavigationAdvisoryIn | None = None
    issued_at: datetime = Field(serialization_alias="issuedAt")
    acked_at: datetime | None = Field(default=None, serialization_alias="ackedAt")

    model_config = {"populate_by_name": True}


class CommandAckRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=64)
    command_id: int = Field(ge=1)


class HardwareStatus(BaseModel):
    """Everything the Hardware / Vessel Telemetry panel needs in one call."""

    device_id: str = Field(serialization_alias="deviceId")
    online: bool
    last_seen: datetime | None = Field(default=None, serialization_alias="lastSeen")
    seconds_since_last_seen: float | None = Field(
        default=None, serialization_alias="secondsSinceLastSeen"
    )
    last_telemetry: TelemetryOut | None = Field(default=None, serialization_alias="lastTelemetry")
    current_command: CommandOut | None = Field(default=None, serialization_alias="currentCommand")

    model_config = {"populate_by_name": True}


class PacketLossStats(BaseModel):
    """Real-time packet-loss statistics for the ESP32 → backend telemetry link.

    Computed from sequence-number gaps within a rolling time window.
    The ESP32 increments its sequence counter before each send attempt,
    so missing sequence numbers represent genuinely lost packets.
    """

    device_id: str = Field(serialization_alias="deviceId")
    window_s: float = Field(
        serialization_alias="windowS",
        description="Observation window in seconds",
    )
    packets_sent: int = Field(
        serialization_alias="packetsSent",
        description="Total packets ESP32 attempted in window (max_seq - min_seq + 1)",
    )
    packets_received: int = Field(
        serialization_alias="packetsReceived",
        description="Distinct packets actually received by backend",
    )
    packets_lost: int = Field(
        serialization_alias="packetsLost",
        description="packets_sent - packets_received",
    )
    packet_loss_pct: float = Field(
        serialization_alias="packetLossPct",
        description="Loss percentage (0-100)",
    )
    min_sequence: int | None = Field(
        default=None,
        serialization_alias="minSequence",
        description="Lowest sequence in window",
    )
    max_sequence: int | None = Field(
        default=None,
        serialization_alias="maxSequence",
        description="Highest sequence in window",
    )
    is_connected: bool = Field(
        serialization_alias="isConnected",
        description="Whether the device is currently online",
    )
    last_seen: datetime | None = Field(default=None, serialization_alias="lastSeen")

    model_config = {"populate_by_name": True}


class PacketLossHistoryPoint(BaseModel):
    """A single data point for the live packet-loss graph."""

    timestamp: datetime
    packet_loss_pct: float = Field(serialization_alias="packetLossPct")
    packets_sent: int = Field(serialization_alias="packetsSent")
    packets_received: int = Field(serialization_alias="packetsReceived")
    packets_lost: int = Field(serialization_alias="packetsLost")

    model_config = {"populate_by_name": True}
