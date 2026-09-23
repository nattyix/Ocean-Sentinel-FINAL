"""Tests for risk -> hardware command mapping (Sprint 6)."""

from app.schemas.fusion import MaritimeRisk
from app.schemas.hardware import HardwareCommand
from app.services.hardware.alerting import buzzer_active, command_for_risk, command_message


def test_command_for_risk_mapping() -> None:
    assert command_for_risk(MaritimeRisk.SAFE) == HardwareCommand.SAFE
    assert command_for_risk(MaritimeRisk.LOW) == HardwareCommand.SAFE
    assert command_for_risk(MaritimeRisk.MODERATE) == HardwareCommand.WARNING
    assert command_for_risk(MaritimeRisk.HIGH) == HardwareCommand.CRITICAL
    assert command_for_risk(MaritimeRisk.CRITICAL) == HardwareCommand.CRITICAL


def test_buzzer_only_activates_for_critical() -> None:
    assert buzzer_active(HardwareCommand.SAFE) is False
    assert buzzer_active(HardwareCommand.WARNING) is False
    assert buzzer_active(HardwareCommand.CRITICAL) is True


def test_command_message_names_tier_command_and_source() -> None:
    message = command_message(HardwareCommand.CRITICAL, MaritimeRisk.HIGH, "fusion")
    assert "HIGH" in message
    assert "CRITICAL" in message
    assert "buzzer" in message
    assert "fusion" in message


def test_command_message_for_safe_has_no_buzzer() -> None:
    message = command_message(HardwareCommand.SAFE, MaritimeRisk.SAFE, "manual")
    assert "buzzer" not in message
