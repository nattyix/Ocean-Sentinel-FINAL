"""Maritime communication event simulator.

No public dataset of real maritime comm traffic exists (restricted,
often encrypted), so this pillar's data is explicitly simulated.
Every generated event is seeded and reproducible so the resulting
dataset is a documented, versioned artifact rather than arbitrary noise.

The simulator produces three anomaly types:
- dropout
- jamming-like degradation
- message-frequency irregularity

Message-frequency irregularity is represented by genuine variation in
the timestamp interval between consecutive communication events.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any


class AnomalyType(StrEnum):
    DROPOUT = "dropout"
    JAMMING_LIKE_DEGRADATION = "jamming_like_degradation"
    MESSAGE_FREQUENCY_IRREGULARITY = "message_frequency_irregularity"


@dataclass(frozen=True)
class SimulatedCommEvent:
    timestamp: datetime
    latency_ms: float
    packet_loss_pct: float
    signal_strength_dbm: float
    satellite_link_up: bool
    dropout_duration_s: float
    injected_anomaly_type: AnomalyType | None


@dataclass(frozen=True)
class CommSimulatorConfig:
    """Explicit simulation parameters for reproducible experiments."""

    baseline_latency_ms: float = 450.0
    baseline_packet_loss_pct: float = 0.5
    baseline_signal_strength_dbm: float = -85.0
    anomaly_probability: float = 0.05
    interval_minutes: int = 10

    # Message-frequency irregularity parameters.
    # These define the interval between consecutive communication events.
    frequency_irregularity_min_minutes: float = 2.0
    frequency_irregularity_max_minutes: float = 25.0


def generate_comm_series(
    start: datetime,
    count: int,
    config: CommSimulatorConfig = CommSimulatorConfig(),
    seed: int | None = 42,
) -> list[SimulatedCommEvent]:
    """Generate a reproducible series of simulated communication events."""

    if count <= 0:
        return []

    if config.interval_minutes <= 0:
        raise ValueError("interval_minutes must be greater than zero.")

    if (
        config.frequency_irregularity_min_minutes <= 0
        or config.frequency_irregularity_max_minutes
        <= config.frequency_irregularity_min_minutes
    ):
        raise ValueError(
            "Frequency irregularity interval bounds must be positive and "
            "min must be smaller than max."
        )

    rng = random.Random(seed)
    events: list[SimulatedCommEvent] = []
    timestamp = start

    for index in range(count):
        anomaly = _maybe_inject_anomaly(rng, config)

        if anomaly == AnomalyType.DROPOUT:
            latency = config.baseline_latency_ms * rng.uniform(3.0, 8.0)
            packet_loss = rng.uniform(60.0, 100.0)
            signal = config.baseline_signal_strength_dbm - rng.uniform(15.0, 30.0)
            link_up = False
            dropout_s = rng.uniform(60.0, 600.0)

        elif anomaly == AnomalyType.JAMMING_LIKE_DEGRADATION:
            latency = config.baseline_latency_ms * rng.uniform(1.5, 3.0)
            packet_loss = rng.uniform(20.0, 60.0)
            signal = config.baseline_signal_strength_dbm - rng.uniform(8.0, 18.0)
            link_up = True
            dropout_s = 0.0

        elif anomaly == AnomalyType.MESSAGE_FREQUENCY_IRREGULARITY:
            latency = config.baseline_latency_ms * rng.uniform(1.1, 1.8)
            packet_loss = config.baseline_packet_loss_pct * rng.uniform(2.0, 5.0)
            signal = config.baseline_signal_strength_dbm + rng.uniform(-3.0, 3.0)
            link_up = True
            dropout_s = 0.0

        else:
            latency = config.baseline_latency_ms * rng.uniform(0.85, 1.15)
            packet_loss = max(
                0.0,
                config.baseline_packet_loss_pct + rng.uniform(-0.3, 0.3),
            )
            signal = config.baseline_signal_strength_dbm + rng.uniform(-4.0, 4.0)
            link_up = True
            dropout_s = 0.0

        # The first event establishes the initial timestamp.
        # Every subsequent event advances according to the communication
        # behavior represented by the current event.
        if index > 0:
            interval_minutes = _next_interval_minutes(
                rng,
                anomaly,
                config,
            )
            timestamp += timedelta(minutes=interval_minutes)

        events.append(
            SimulatedCommEvent(
                timestamp=timestamp,
                latency_ms=round(latency, 2),
                packet_loss_pct=round(min(packet_loss, 100.0), 2),
                signal_strength_dbm=round(signal, 2),
                satellite_link_up=link_up,
                dropout_duration_s=round(dropout_s, 2),
                injected_anomaly_type=anomaly,
            )
        )

    return events


def _next_interval_minutes(
    rng: random.Random,
    anomaly: AnomalyType | None,
    config: CommSimulatorConfig,
) -> float:
    """Return the interval before the next communication event."""

    baseline = float(config.interval_minutes)

    if anomaly == AnomalyType.MESSAGE_FREQUENCY_IRREGULARITY:
        # Deliberately irregular message timing. The interval can be
        # substantially shorter or longer than the nominal cadence.
        return rng.uniform(
            config.frequency_irregularity_min_minutes,
            config.frequency_irregularity_max_minutes,
        )

    # Normal communication has small timing jitter rather than perfectly
    # artificial timestamps, which makes the frequency feature more realistic.
    return rng.uniform(
        baseline * 0.95,
        baseline * 1.05,
    )


def _maybe_inject_anomaly(
    rng: random.Random,
    config: CommSimulatorConfig,
) -> AnomalyType | None:
    if rng.random() >= config.anomaly_probability:
        return None

    choices: list[AnomalyType] = list(AnomalyType)
    return rng.choice(choices)


def event_to_record(
    station_db_id: int,
    event: SimulatedCommEvent,
) -> dict[str, Any]:
    return {
        "station_id": station_db_id,
        "timestamp": event.timestamp,
        "latency_ms": event.latency_ms,
        "packet_loss_pct": event.packet_loss_pct,
        "signal_strength_dbm": event.signal_strength_dbm,
        "satellite_link_up": event.satellite_link_up,
        "dropout_duration_s": event.dropout_duration_s,
        "is_simulated": True,
        "injected_anomaly_type": (
            event.injected_anomaly_type.value
            if event.injected_anomaly_type
            else None
        ),
    }