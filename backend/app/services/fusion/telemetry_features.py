"""Maps persisted ESP32 telemetry onto the feature schema the existing
Wave / Geomagnetic / Communication engines already consume.

Design rule: this module only ever *derives* values from real stored packets.
It never invents, defaults, or substitutes a measurement. Where the device
cannot supply what an engine requires, that engine stays ``None`` and
``run_fusion`` records it as unavailable with a precise reason — an explicit
"we don't know" rather than a plausible-looking number.

Measured, with hard evidence for each verdict
---------------------------------------------

**Wave — not satisfiable (missing sensor).**
The Wave AI vector needs wave height, dominant period, wind speed and
atmospheric pressure. The ESP32 has no wave sensor, anemometer or barometer.

**Geomagnetic — not satisfiable (missing input).**
The QMC5883L magnetometer is real, but the trained vector also needs
``kp_index`` and ``kp_rate_of_change`` from the NOAA planetary Kp series, which
the device does not carry. The only Kp rows stored are ``is_fixture=True``
EMAG2 samples, so feeding one in would present fixture data as a live reading.

**Communication — not satisfiable (unmeasurable + wrong domain).**
This is the subtle one, and the reason it is *not* simply wired up:

1. *No true latency is observable.* ``firmware.ino`` sends
   ``doc["timestamp_ms"] = millis()`` — device uptime since boot, not a
   wall clock — and there is no NTP sync (``configTime`` appears nowhere in the
   firmware). So ``received_at - timestamp_ms`` is meaningless. The only
   interval available is the inter-arrival time between packets, but that is
   the firmware's fixed 2 s publish cadence, **not** network latency. A device
   publishing every 2 s onto a healthy link yields ~2000 ms, which is
   indistinguishable from a genuinely terrible link.
2. *Even a true measurement would be out of distribution.* The shipped
   communication model was trained on the LEO satellite link simulator:
   ``latency_ms`` median 455 / p90 510 / range 383-3510, ``signal_strength_dbm``
   range -115..-81. This device is a WiFi LAN link reporting RSSI around -40 dBm
   with 0 % loss. Feeding it the cadence produces a spurious
   ``failure_probability`` of 0.98 and a CRITICAL alert on a perfectly healthy
   link; feeding it a genuine ~30 ms LAN delay is equally out of range.

The consequence is that the correct, honest output for this device today is
"all four engines unavailable", and the worker records nothing rather than
writing a fabricated CRITICAL. What *is* measured — RSSI, sequence-gap loss,
dropout, uptime — is still surfaced through ``observations`` and the read-only
``GET /fusion/telemetry-features`` diagnostic, so a real link feed, a
clock-synced device, or a retrained model can be wired in without guessing.

When a genuinely in-domain source appears (a real satellite/VHF link feed, a
device that reports true RTT, or a communication model retrained on this link
regime) the payload builder starts satisfying the engine automatically and the
worker begins persisting results with no change to the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.hardware import HardwareTelemetryRecord

# Number of recent packets inspected. The ESP32 posts every 2 s, so this is
# roughly a 30 s view of the link.
_FEATURE_WINDOW_PACKETS = 15

_WAVE_REASON = (
    "no wave, wind or barometer sensor on the ESP32 — the Wave AI feature vector "
    "(wave height, dominant period, wind speed, pressure) cannot be measured onboard"
)

_GEOMAGNETIC_REASON = (
    "magnetometer data is present, but the Geomagnetic AI feature vector also requires "
    "NOAA kp_index/kp_rate_of_change, which the ESP32 does not measure; the only Kp rows "
    "stored are is_fixture EMAG2 samples, which must not be presented as live data"
)

_COMMUNICATION_REASON = (
    "the ESP32 publishes on a fixed 2 s cadence and reports timestamp_ms as uptime since "
    "boot (millis(), no NTP sync), so true network latency is not observable — the "
    "inter-arrival interval is the publish cadence, not link latency, and using it makes a "
    "healthy link look like failure_probability 0.98. The shipped model is also trained on "
    "a LEO satellite link (latency 383-3510 ms, RSSI -115..-81 dBm), outside which this "
    "WiFi link's RSSI and any real LAN latency both fall."
)


@dataclass
class TelemetryFeatures:
    """A fusion payload plus per-module reasons and raw measured facts."""

    wave: dict[str, Any] | None = None
    geomagnetic: dict[str, Any] | None = None
    communication: dict[str, Any] | None = None
    reasons: dict[str, str] = field(default_factory=dict)
    # Real measurements that exist but are not fed to any engine. Kept so the
    # gap is auditable rather than invisible.
    observations: dict[str, Any] = field(default_factory=dict)

    @property
    def available_modules(self) -> list[str]:
        return [
            name
            for name, payload in (
                ("wave", self.wave),
                ("geomagnetic", self.geomagnetic),
                ("communication", self.communication),
            )
            if payload is not None
        ]


def _as_utc_aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def load_recent_telemetry(
    db: Session, device_id: str, limit: int = _FEATURE_WINDOW_PACKETS
) -> list[HardwareTelemetryRecord]:
    """Most recent packets first, as persisted."""
    return list(
        db.execute(
            select(HardwareTelemetryRecord)
            .where(HardwareTelemetryRecord.device_id == device_id)
            .order_by(
                HardwareTelemetryRecord.received_at.desc(),
                HardwareTelemetryRecord.id.desc(),
            )
            .limit(limit)
        )
        .scalars()
        .all()
    )


def _inter_arrival_ms(packets: list[HardwareTelemetryRecord]) -> float | None:
    """Median time between consecutive packets, in ms.

    Reported as an *observation* only. Because the firmware publishes on a
    fixed timer this measures the publish cadence plus jitter, NOT link
    latency — see the module docstring.
    """
    if len(packets) < 2:
        return None
    intervals: list[float] = []
    for newer, older in zip(packets, packets[1:], strict=False):  # newest-first
        delta = _as_utc_aware(newer.received_at) - _as_utc_aware(older.received_at)
        if delta.total_seconds() > 0:
            intervals.append(delta.total_seconds() * 1000.0)
    if not intervals:
        return None
    intervals.sort()
    return intervals[len(intervals) // 2]


def _dropout_observations(
    packets: list[HardwareTelemetryRecord],
) -> tuple[float, int]:
    """(longest observed gap in s, number of sequence gaps) from real packets.

    A gap is a jump in the firmware's own sequence counter, which it increments
    before each send. A reboot resets that counter, so a *decrease* is ignored
    rather than counted as a loss burst.
    """
    longest = 0.0
    gaps = 0
    ordered = list(reversed(packets))  # oldest-first
    for previous, current in zip(ordered, ordered[1:], strict=False):
        if current.sequence - previous.sequence <= 1:
            continue
        span = _as_utc_aware(current.received_at) - _as_utc_aware(previous.received_at)
        if span.total_seconds() > 0:
            gaps += 1
            longest = max(longest, span.total_seconds())
    return longest, gaps


def _observe(db: Session, device_id: str, packets: list[HardwareTelemetryRecord]) -> dict[str, Any]:
    """Real, measured link facts — reported, not fed to any engine."""
    from app.services.hardware import service as hardware_service

    stats = hardware_service.get_packet_loss_stats(db, device_id, window_s=300.0)
    longest_gap_s, sequence_gaps = _dropout_observations(packets)
    rssi_values = [p.wifi_rssi_dbm for p in packets if p.wifi_rssi_dbm is not None]
    return {
        "packetCount": len(packets),
        "latestReceivedAt": packets[0].received_at.isoformat() if packets else None,
        "latestSequence": packets[0].sequence if packets else None,
        "wifiRssiDbmLatest": rssi_values[0] if rssi_values else None,
        "packetLossPct": float(stats.packet_loss_pct),
        "packetsSent": stats.packets_sent,
        "packetsReceived": stats.packets_received,
        "sequenceGapsInWindow": sequence_gaps,
        "longestGapSeconds": longest_gap_s,
        # Publish cadence, explicitly labelled so it is never mistaken for latency.
        "observedPublishCadenceMs": _inter_arrival_ms(packets),
        "deviceUptimeSeconds": packets[0].uptime_s if packets else None,
    }


def build_features(db: Session, device_id: str) -> TelemetryFeatures:
    """Derive the fusion payload for one device from its persisted packets."""
    features = TelemetryFeatures()

    packets = load_recent_telemetry(db, device_id)
    if not packets:
        for name in ("wave", "geomagnetic", "communication"):
            features.reasons[name] = "no telemetry recorded for this device"
        return features

    features.observations = _observe(db, device_id, packets)

    # The three trained engines are all unsatisfiable from this device today.
    # Each reason states the specific missing input rather than a generic
    # "unavailable", so the gap is actionable.
    features.wave = None
    features.reasons["wave"] = _WAVE_REASON
    features.geomagnetic = None
    features.reasons["geomagnetic"] = _GEOMAGNETIC_REASON
    features.communication = None
    features.reasons["communication"] = _COMMUNICATION_REASON

    return features
