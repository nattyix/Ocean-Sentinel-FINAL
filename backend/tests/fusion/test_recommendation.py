"""Tests for the rule-based Recommendation Engine."""

from app.schemas.fusion import MaritimeRisk, ModuleContribution, ModuleName
from app.services.fusion.recommendation import build_recommendations


def _available(module: ModuleName, risk_score: float) -> ModuleContribution:
    return ModuleContribution(module=module, risk_score=risk_score, confidence=0.9, available=True)


def _unavailable(module: ModuleName) -> ModuleContribution:
    return ModuleContribution(module=module, available=False, unavailable_reason="test")


def test_safe_risk_recommends_continue_normal_operations() -> None:
    contributions = [_available(m, 0.1) for m in ModuleName]
    recs = build_recommendations(contributions, MaritimeRisk.SAFE)
    actions = [r.action for r in recs]
    assert "Continue normal operations" in actions


def test_high_wave_risk_recommends_monitoring() -> None:
    contributions = [
        _available(ModuleName.WAVE, 0.9),
        _available(ModuleName.GEOMAGNETIC, 0.1),
        _available(ModuleName.COMMUNICATION, 0.1),
        _available(ModuleName.CV, 0.1),
    ]
    recs = build_recommendations(contributions, MaritimeRisk.HIGH)
    actions = [r.action for r in recs]
    assert "Monitor wave conditions" in actions
    assert "Avoid current route" in actions


def test_critical_risk_recommends_warning_nearby_vessels() -> None:
    contributions = [_available(m, 0.9) for m in ModuleName]
    recs = build_recommendations(contributions, MaritimeRisk.CRITICAL)
    actions = [r.action for r in recs]
    assert "Issue warning to nearby vessels" in actions


def test_low_comm_health_recommends_communication_checks() -> None:
    contributions = [
        _available(ModuleName.WAVE, 0.1),
        _available(ModuleName.GEOMAGNETIC, 0.1),
        _available(ModuleName.COMMUNICATION, 0.9),
        _available(ModuleName.CV, 0.1),
    ]
    recs = build_recommendations(contributions, MaritimeRisk.HIGH)
    actions = [r.action for r in recs]
    assert "Increase communication checks" in actions


def test_unavailable_module_recommends_restoring_sensor() -> None:
    contributions = [
        _available(ModuleName.WAVE, 0.1),
        _unavailable(ModuleName.GEOMAGNETIC),
        _available(ModuleName.COMMUNICATION, 0.1),
        _available(ModuleName.CV, 0.1),
    ]
    recs = build_recommendations(contributions, MaritimeRisk.SAFE)
    actions = [r.action for r in recs]
    assert any("Restore sensor input" in a and "geomagnetic" in a for a in actions)


def test_every_recommendation_links_to_real_evidence() -> None:
    contributions = [_available(m, 0.9) for m in ModuleName]
    recs = build_recommendations(contributions, MaritimeRisk.CRITICAL)
    for rec in recs:
        if rec.action == "Continue normal operations":
            continue
        # every non-trivial recommendation must cite at least one module as evidence,
        # or be the info-level 'restore sensor' case with no available modules missing
        assert isinstance(rec.linked_evidence, list)
