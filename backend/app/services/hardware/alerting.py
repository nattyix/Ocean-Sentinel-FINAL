"""Risk -> hardware command mapping — the single source of truth.

The Fusion Engine produces a 5-tier MaritimeRisk; the physical prototype has
three actuator states. This module owns the (deliberately coarse) mapping so
no caller invents its own LED/buzzer semantics:

    SAFE / LOW      -> SAFE     (green LED)
    MODERATE        -> WARNING  (yellow LED)
    HIGH / CRITICAL -> CRITICAL (red LED + buzzer)

The mapping is centralised here (mirroring how risk_aggregator.py centralises
score->tier) and is exercised directly by tests — the hardware alert is
generated from the real Fusion Engine state, never from fabricated values.
"""

from __future__ import annotations

from app.schemas.fusion import MaritimeRisk
from app.schemas.hardware import HardwareCommand

_COMMAND_FOR_RISK: dict[MaritimeRisk, HardwareCommand] = {
    MaritimeRisk.SAFE: HardwareCommand.SAFE,
    MaritimeRisk.LOW: HardwareCommand.SAFE,
    MaritimeRisk.MODERATE: HardwareCommand.WARNING,
    MaritimeRisk.HIGH: HardwareCommand.CRITICAL,
    MaritimeRisk.CRITICAL: HardwareCommand.CRITICAL,
}

_BUZZER_ALWAYS_ON = frozenset({HardwareCommand.CRITICAL})


def command_for_risk(tier: MaritimeRisk) -> HardwareCommand:
    """Map a Fusion Engine risk tier to the physical alert command."""
    return _COMMAND_FOR_RISK[tier]


def buzzer_active(command: HardwareCommand) -> bool:
    """True when the firmware should drive the buzzer (CRITICAL only)."""
    return command in _BUZZER_ALWAYS_ON


def command_message(command: HardwareCommand, tier: MaritimeRisk, source: str) -> str:
    """Human-readable message stored with the command and shown on the dashboard."""
    buzzer = " (buzzer active)" if buzzer_active(command) else ""
    return f"Fusion {tier.value} -> {command.value}{buzzer} [source: {source}]"
