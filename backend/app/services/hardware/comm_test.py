"""Communication-loss simulation (TEST MODE) — controlled fault injection at
the telemetry ingestion boundary.

Purpose: demonstrate the real communication-loss pipeline (packet counters,
packet-loss calculation, graph, health status, voice alerts) from the
dashboard WITHOUT unplugging USB, dropping Wi-Fi, or restarting anything.

While active, every telemetry POST for the target device is acknowledged but
intentionally NOT delivered to the persistence layer, so:

- the ESP32 keeps running normally (Wi-Fi up, sensors reading, commands
  polling — nothing hardware-side changes),
- the backend's receiving pipeline genuinely stops receiving packets,
- the existing sequence-gap / heartbeat-staleness detection in
  app.services.hardware.service notices the loss and every downstream
  consumer (counters, graph, health, voice) reacts through the normal path.

Honesty constraint: this module never fabricates packet numbers. It only
suppresses delivery and *observes* which sequences were suppressed (a network
black box would hide them; our injection point can legitimately report them).
The lost/percentage values shown on the dashboard are still computed by the
unchanged packet-loss calculation from those observed gaps.

The state is deliberately process-local runtime state (not DB): it is an
ephemeral demo control, like a chaos-engineering switch, and must never
outlive or corrupt real telemetry records.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

# Dropped-packet observations are kept briefly so any stats window the UI may
# request (largest current window: 300 s history) still sees them after the
# simulation stops — mirroring how a real outage's gaps remain visible in a
# rolling window until they age out. Pruned aggressively to stay bounded.
_DROP_EVENT_TTL_S = 600.0
_MAX_DROP_EVENTS = 2000


@dataclass(frozen=True)
class DroppedPacket:
    """One telemetry packet observed at the ingestion boundary but not
    delivered to the receiving pipeline while TEST MODE was active."""

    sequence: int
    dropped_at: datetime


@dataclass
class _CommTestState:
    active: bool = False
    device_id: str | None = None
    started_at: datetime | None = None
    dropped: list[DroppedPacket] = field(default_factory=list)
    last_dropped_sequence: int | None = None


class CommTestController:
    """Thread-safe holder for the simulation state.

    FastAPI runs sync endpoints in a threadpool, so telemetry POSTs (ESP32)
    and dashboard control calls (start/stop/status) can interleave — all
    access is guarded by a lock.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = _CommTestState()

    # --- dashboard controls -------------------------------------------------

    def start(self, device_id: str) -> _CommTestState:
        with self._lock:
            if not self._state.active:
                self._state = _CommTestState(
                    active=True, device_id=device_id, started_at=datetime.now(UTC)
                )
            return self._snapshot_locked()

    def stop(self) -> _CommTestState:
        with self._lock:
            self._state.active = False
            return self._snapshot_locked()

    def status(self) -> _CommTestState:
        with self._lock:
            return self._snapshot_locked()

    def reset(self) -> None:
        """Clear all simulation state (test isolation / ops tooling — not
        exposed via the API on purpose)."""
        with self._lock:
            self._state = _CommTestState()

    # --- ingestion-boundary hooks --------------------------------------------

    def is_blocking(self, device_id: str) -> bool:
        with self._lock:
            return self._state.active and self._state.device_id == device_id

    def record_drop(self, device_id: str, sequence: int) -> None:
        """Observe one suppressed telemetry packet (called by the ingestion
        path instead of persisting it)."""
        now = datetime.now(UTC)
        with self._lock:
            if not (self._state.active and self._state.device_id == device_id):
                return
            self._state.dropped.append(DroppedPacket(sequence=sequence, dropped_at=now))
            self._state.last_dropped_sequence = sequence
            self._prune_locked(now)

    def drops_in_window(self, device_id: str, cutoff: datetime) -> list[DroppedPacket]:
        """Suppressed packets observed since ``cutoff`` (aware UTC), oldest first."""
        with self._lock:
            self._prune_locked(datetime.now(UTC))
            if self._state.device_id != device_id:
                return []
            return [d for d in self._state.dropped if d.dropped_at >= cutoff]

    # --- internals ------------------------------------------------------------

    def _snapshot_locked(self) -> _CommTestState:
        # Shallow copy is enough: dropped list is only appended/pruned under
        # the same lock, and callers treat the snapshot as read-only.
        return _CommTestState(
            active=self._state.active,
            device_id=self._state.device_id,
            started_at=self._state.started_at,
            dropped=list(self._state.dropped),
            last_dropped_sequence=self._state.last_dropped_sequence,
        )

    def _prune_locked(self, now: datetime) -> None:
        cutoff = now - timedelta(seconds=_DROP_EVENT_TTL_S)
        self._state.dropped = [d for d in self._state.dropped if d.dropped_at >= cutoff]
        if len(self._state.dropped) > _MAX_DROP_EVENTS:
            self._state.dropped = self._state.dropped[-_MAX_DROP_EVENTS:]


def snapshot_to_status(snapshot: _CommTestState) -> dict[str, object]:
    """Flatten a controller snapshot into CommTestStatus-compatible fields."""
    return {
        "active": snapshot.active,
        "device_id": snapshot.device_id,
        "started_at": snapshot.started_at,
        "dropped_packets": len(snapshot.dropped),
        "last_dropped_sequence": snapshot.last_dropped_sequence,
    }


comm_test = CommTestController()
