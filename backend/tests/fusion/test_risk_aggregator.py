"""Tests for risk_score -> MaritimeRisk tier mapping."""

from app.schemas.fusion import MaritimeRisk
from app.services.fusion.risk_aggregator import risk_score_to_tier


def test_boundaries() -> None:
    assert risk_score_to_tier(0.0) == MaritimeRisk.SAFE
    assert risk_score_to_tier(0.19) == MaritimeRisk.SAFE
    assert risk_score_to_tier(0.2) == MaritimeRisk.LOW
    assert risk_score_to_tier(0.39) == MaritimeRisk.LOW
    assert risk_score_to_tier(0.4) == MaritimeRisk.MODERATE
    assert risk_score_to_tier(0.59) == MaritimeRisk.MODERATE
    assert risk_score_to_tier(0.6) == MaritimeRisk.HIGH
    assert risk_score_to_tier(0.79) == MaritimeRisk.HIGH
    assert risk_score_to_tier(0.8) == MaritimeRisk.CRITICAL
    assert risk_score_to_tier(1.0) == MaritimeRisk.CRITICAL
