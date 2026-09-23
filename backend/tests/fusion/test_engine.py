"""Tests for the core weighted confidence fusion algorithm — pure function,
no models/DB required."""

import math

from app.schemas.fusion import ModuleContribution, ModuleName
from app.services.fusion.engine import fuse


def _contribution(module: ModuleName, risk_score: float, confidence: float) -> ModuleContribution:
    return ModuleContribution(
        module=module, risk_score=risk_score, confidence=confidence, available=True
    )


def test_fuse_all_modules_available_produces_weighted_average() -> None:
    contributions = [
        _contribution(ModuleName.WAVE, 0.8, 0.9),
        _contribution(ModuleName.GEOMAGNETIC, 0.2, 0.9),
        _contribution(ModuleName.COMMUNICATION, 0.1, 0.9),
        _contribution(ModuleName.CV, 0.7, 0.9),
    ]
    outcome = fuse(contributions)
    assert 0.0 <= outcome.risk_score <= 1.0
    # wave (0.35 weight) and cv (0.25 weight) dominate — expect risk pulled toward their scores
    assert outcome.risk_score > 0.3


def test_fuse_no_modules_available_returns_zero_confidence() -> None:
    contributions = [
        ModuleContribution(module=m, available=False, unavailable_reason="no input")
        for m in ModuleName
    ]
    outcome = fuse(contributions)
    assert outcome.risk_score == 0.0
    assert outcome.overall_confidence == 0.0
    assert outcome.contributing_factors == {}


def test_fuse_single_module_available_uses_only_that_module() -> None:
    contributions = [
        _contribution(ModuleName.WAVE, 0.9, 0.8),
        ModuleContribution(module=ModuleName.GEOMAGNETIC, available=False, unavailable_reason="x"),
        ModuleContribution(
            module=ModuleName.COMMUNICATION, available=False, unavailable_reason="x"
        ),
        ModuleContribution(module=ModuleName.CV, available=False, unavailable_reason="x"),
    ]
    outcome = fuse(contributions)
    assert math.isclose(outcome.risk_score, 0.9, abs_tol=1e-9)
    assert outcome.contributing_factors == {"wave": 100.0}


def test_fuse_zero_confidence_modules_falls_back_to_equal_weighting() -> None:
    contributions = [
        _contribution(ModuleName.WAVE, 0.8, 0.0),
        _contribution(ModuleName.CV, 0.2, 0.0),
    ]
    outcome = fuse(contributions)
    assert outcome.overall_confidence == 0.0
    assert outcome.risk_score == 0.5  # simple average of 0.8 and 0.2 when weights are all zero


def test_fuse_low_confidence_module_contributes_less_than_high_confidence_module() -> None:
    """Two modules with opposing risk signals — the more confident one should dominate."""
    high_conf_low_risk = [
        _contribution(ModuleName.WAVE, 0.1, 0.95),
        _contribution(ModuleName.CV, 0.9, 0.05),
    ]
    outcome = fuse(high_conf_low_risk)
    # wave has both higher base weight (0.35 vs 0.25) and much higher confidence — should dominate
    assert outcome.risk_score < 0.5


def test_fuse_conflicting_predictions_still_produces_valid_result() -> None:
    """Wave says high risk, CV says low risk — fusion should not crash, just blend."""
    contributions = [
        _contribution(ModuleName.WAVE, 0.95, 0.9),
        _contribution(ModuleName.GEOMAGNETIC, 0.05, 0.9),
        _contribution(ModuleName.COMMUNICATION, 0.9, 0.9),
        _contribution(ModuleName.CV, 0.05, 0.9),
    ]
    outcome = fuse(contributions)
    assert 0.0 <= outcome.risk_score <= 1.0
    assert math.isclose(sum(outcome.contributing_factors.values()), 100.0, abs_tol=0.5)
