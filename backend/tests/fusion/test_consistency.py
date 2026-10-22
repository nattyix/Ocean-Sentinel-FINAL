from app.schemas.fusion import ModuleContribution, ModuleName
from app.services.fusion.consistency import calculate_consistency


def make_contribution(
    module: ModuleName,
    risk_score: float,
    confidence: float = 0.9,
    available: bool = True,
) -> ModuleContribution:
    return ModuleContribution(
        module=module,
        risk_score=risk_score,
        confidence=confidence,
        available=available,
    )


def test_agreeing_modules_have_high_consistency():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.30),
        make_contribution(ModuleName.GEOMAGNETIC, 0.30),
        make_contribution(ModuleName.COMMUNICATION, 0.30),
    ]

    result = calculate_consistency(contributions)

    assert result.consistency_score == 1.0
    assert result.consistency_level == "HIGH"
    assert result.risk_score_range == 0.0
    assert result.disagreement_modules == []


def test_moderately_different_modules_have_moderate_consistency():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.20),
        make_contribution(ModuleName.GEOMAGNETIC, 0.40),
        make_contribution(ModuleName.COMMUNICATION, 0.50),
    ]

    result = calculate_consistency(contributions)

    assert 0.50 <= result.consistency_score < 0.80
    assert result.consistency_level == "MODERATE"
    assert result.risk_score_range == 0.30
    assert result.disagreement_modules == []


def test_strongly_disagreeing_modules_have_low_consistency():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.05),
        make_contribution(ModuleName.GEOMAGNETIC, 0.90),
        make_contribution(ModuleName.COMMUNICATION, 0.10),
    ]

    result = calculate_consistency(contributions)

    assert result.consistency_score < 0.50
    assert result.consistency_level == "LOW"
    assert result.risk_score_range == 0.85
    assert "geomagnetic" in result.disagreement_modules


def test_single_module_is_insufficient_data():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.40),
    ]

    result = calculate_consistency(contributions)

    assert result.consistency_score == 0.0
    assert result.consistency_level == "INSUFFICIENT_DATA"
    assert result.available_modules == ["wave"]


def test_no_modules_is_insufficient_data():
    result = calculate_consistency([])

    assert result.consistency_score == 0.0
    assert result.consistency_level == "INSUFFICIENT_DATA"
    assert result.available_modules == []
    assert result.highest_risk_module is None
    assert result.lowest_risk_module is None


def test_unavailable_modules_are_excluded():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.20),
        make_contribution(
            ModuleName.GEOMAGNETIC,
            0.90,
            available=False,
        ),
        make_contribution(ModuleName.COMMUNICATION, 0.20),
    ]

    result = calculate_consistency(contributions)

    assert result.available_modules == [
        "wave",
        "communication",
    ]
    assert result.risk_scores == {
        "wave": 0.20,
        "communication": 0.20,
    }
    assert result.consistency_score == 1.0
    assert result.consistency_level == "HIGH"


def test_modules_without_risk_scores_are_excluded():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.30),
        ModuleContribution(
            module=ModuleName.GEOMAGNETIC,
            risk_score=None,
            confidence=0.9,
            available=True,
        ),
        make_contribution(ModuleName.COMMUNICATION, 0.30),
    ]

    result = calculate_consistency(contributions)

    assert result.available_modules == [
        "wave",
        "communication",
    ]
    assert result.consistency_score == 1.0
    assert result.consistency_level == "HIGH"


def test_highest_and_lowest_risk_modules_are_identified():
    contributions = [
        make_contribution(ModuleName.WAVE, 0.20),
        make_contribution(ModuleName.GEOMAGNETIC, 0.80),
        make_contribution(ModuleName.COMMUNICATION, 0.40),
    ]

    result = calculate_consistency(contributions)

    assert result.highest_risk_module == "geomagnetic"
    assert result.lowest_risk_module == "wave"


def test_consistency_does_not_depend_on_confidence():
    contributions_a = [
        make_contribution(ModuleName.WAVE, 0.20, confidence=0.1),
        make_contribution(ModuleName.GEOMAGNETIC, 0.60, confidence=0.9),
    ]

    contributions_b = [
        make_contribution(ModuleName.WAVE, 0.20, confidence=0.9),
        make_contribution(ModuleName.GEOMAGNETIC, 0.60, confidence=0.1),
    ]

    result_a = calculate_consistency(contributions_a)
    result_b = calculate_consistency(contributions_b)

    assert result_a.consistency_score == result_b.consistency_score
    assert result_a.risk_score_range == result_b.risk_score_range
