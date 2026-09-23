"""Cross-modal consistency analysis for Ocean Sentinel Fusion.

Measures agreement between the normalized risk scores produced by the
available independent AI modules.

This is a diagnostic consistency signal, not a replacement for the
existing weighted-confidence Fusion risk score. It does not claim that
agreement itself represents maritime risk.

Method:
    1. Collect available module risk scores.
    2. Calculate the population standard deviation of those scores.
    3. Convert dispersion into a bounded consistency score:
           consistency_score = max(0, 1 - std_dev / MAX_DISPERSION)
    4. Classify the agreement level using explicit thresholds.
    5. Identify the highest-risk and lowest-risk modules.

With scores constrained to [0, 1], the maximum possible population
standard deviation is 0.5, so MAX_DISPERSION = 0.5 normalizes the
measure to [0, 1].

No training data is required.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from app.schemas.fusion import ModuleContribution


MAX_DISPERSION = 0.5

HIGH_CONSISTENCY_THRESHOLD = 0.80
MODERATE_CONSISTENCY_THRESHOLD = 0.50


@dataclass(frozen=True)
class ConsistencyResult:
    """Result of cross-modal agreement analysis."""

    consistency_score: float
    consistency_level: str
    available_modules: list[str]
    risk_scores: dict[str, float]
    highest_risk_module: str | None
    lowest_risk_module: str | None
    risk_score_range: float
    standard_deviation: float
    disagreement_modules: list[str]


def _population_standard_deviation(values: list[float]) -> float:
    """Return the population standard deviation for a non-empty list."""
    if not values:
        return 0.0

    mean = sum(values) / len(values)

    variance = sum(
        (value - mean) ** 2
        for value in values
    ) / len(values)

    return sqrt(variance)


def _consistency_level(score: float) -> str:
    """Map the consistency score to an interpretable agreement level."""
    if score >= HIGH_CONSISTENCY_THRESHOLD:
        return "HIGH"

    if score >= MODERATE_CONSISTENCY_THRESHOLD:
        return "MODERATE"

    return "LOW"


def calculate_consistency(
    contributions: list[ModuleContribution],
) -> ConsistencyResult:
    """Calculate cross-modal consistency from available module risks.

    Unavailable modules and modules without a risk score are excluded.

    The calculation is intentionally independent of the existing weighted
    Fusion engine. It therefore does not alter the current risk score.
    """
    available = [
        contribution
        for contribution in contributions
        if contribution.available
        and contribution.risk_score is not None
    ]

    risk_scores = {
        contribution.module.value: float(contribution.risk_score)
        for contribution in available
    }

    module_names = list(risk_scores.keys())

    # Cross-modal consistency cannot be measured with fewer than
    # two available modules.
    if len(available) < 2:
        if not available:
            return ConsistencyResult(
                consistency_score=0.0,
                consistency_level="INSUFFICIENT_DATA",
                available_modules=[],
                risk_scores={},
                highest_risk_module=None,
                lowest_risk_module=None,
                risk_score_range=0.0,
                standard_deviation=0.0,
                disagreement_modules=[],
            )

        contribution = available[0]
        module_name = contribution.module.value
        risk_score = float(contribution.risk_score)

        return ConsistencyResult(
            consistency_score=0.0,
            consistency_level="INSUFFICIENT_DATA",
            available_modules=[module_name],
            risk_scores={module_name: risk_score},
            highest_risk_module=module_name,
            lowest_risk_module=module_name,
            risk_score_range=0.0,
            standard_deviation=0.0,
            disagreement_modules=[],
        )

    values = list(risk_scores.values())

    standard_deviation = _population_standard_deviation(values)

    consistency_score = max(
        0.0,
        min(
            1.0,
            1.0 - (standard_deviation / MAX_DISPERSION),
        ),
    )

    highest_risk_module = max(
        risk_scores,
        key=risk_scores.get,
    )

    lowest_risk_module = min(
        risk_scores,
        key=risk_scores.get,
    )

    risk_score_range = max(values) - min(values)

    level = _consistency_level(consistency_score)

    disagreement_modules: list[str] = []

    mean_risk = sum(values) / len(values)

    for module, score in risk_scores.items():
        if abs(score - mean_risk) > 0.25:
            disagreement_modules.append(module)

    return ConsistencyResult(
        consistency_score=round(consistency_score, 6),
        consistency_level=level,
        available_modules=module_names,
        risk_scores=risk_scores,
        highest_risk_module=highest_risk_module,
        lowest_risk_module=lowest_risk_module,
        risk_score_range=round(risk_score_range, 6),
        standard_deviation=round(standard_deviation, 6),
        disagreement_modules=disagreement_modules,
    )