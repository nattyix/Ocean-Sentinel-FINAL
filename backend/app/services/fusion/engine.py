"""Weighted Confidence Fusion — the core algorithm.

Strategy justification (see docs/fusion-engine.md for the full comparison
against Bayesian fusion, stacking/meta-learners, fuzzy logic, and voting
ensembles): no labeled fusion-level ground truth exists (no historical
record of "these four engine outputs together = this real maritime
outcome"), which rules out any trained combiner. Weighted Confidence
Fusion needs no training data, is fully interpretable (every contributing
percentage traces to a real engine output), and degrades gracefully when
a module is unavailable — exactly what's needed here.

Formula:
    effective_weight_i = base_weight_i * confidence_i   (for available modules)
    risk_score = sum(effective_weight_i * risk_score_i) / sum(effective_weight_i)

A module with zero confidence contributes zero regardless of its base
weight; an unavailable module is excluded and the remaining weights
renormalize automatically via the division — no special-casing needed.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.fusion import ModuleContribution, ModuleName

# Base weights match the SDD's originally-specified Ocean Sentinel Risk Index
# (§6.4): wave=0.35, geomagnetic=0.20, communication=0.20, seastate(CV)=0.25.
# Kept identical here rather than re-derived, since no new evidence exists to
# justify changing them and consistency with the original design doc matters.
BASE_WEIGHTS: dict[ModuleName, float] = {
    ModuleName.WAVE: 0.35,
    ModuleName.GEOMAGNETIC: 0.20,
    ModuleName.COMMUNICATION: 0.20,
    ModuleName.CV: 0.25,
}


@dataclass
class FusionOutcome:
    risk_score: float
    overall_confidence: float
    contributing_factors: dict[str, float]  # module -> % contribution (sums to 100)


def fuse(contributions: list[ModuleContribution]) -> FusionOutcome:
    """Combine module contributions into one risk score via weighted confidence fusion."""
    available = [c for c in contributions if c.available and c.risk_score is not None]

    if not available:
        # Every module unavailable — fusion cannot produce a meaningful risk
        # score. Return a neutral, zero-confidence result rather than raising,
        # so the API can still respond with a clear "insufficient data" state
        # (tested explicitly — see tests/fusion/test_engine.py).
        return FusionOutcome(risk_score=0.0, overall_confidence=0.0, contributing_factors={})

    # mypy can't narrow risk_score's Optional-ness across the list comprehension
    # above, so extract it explicitly here as a guaranteed-float lookup.
    risk_scores: dict[ModuleName, float] = {
        c.module: c.risk_score for c in available if c.risk_score is not None
    }

    effective_weights: dict[ModuleName, float] = {}
    for c in available:
        base = BASE_WEIGHTS[c.module]
        confidence = c.confidence if c.confidence is not None else 0.5
        effective_weights[c.module] = base * confidence

    total_weight = sum(effective_weights.values())

    if total_weight == 0:
        # Every available module reported zero confidence — treat as
        # equally-weighted rather than divide-by-zero.
        n = len(available)
        risk_score = sum(risk_scores[c.module] for c in available) / n
        contributing_factors = {c.module.value: round(100 / n, 1) for c in available}
        return FusionOutcome(
            risk_score=risk_score, overall_confidence=0.0, contributing_factors=contributing_factors
        )

    risk_score = (
        sum(effective_weights[c.module] * risk_scores[c.module] for c in available) / total_weight
    )

    # Overall confidence: weighted average of each module's own confidence,
    # weighted by its base importance — reflects both how sure each module
    # is AND how much that module matters to the overall assessment.
    overall_confidence = sum(
        BASE_WEIGHTS[c.module] * (c.confidence or 0.0) for c in available
    ) / sum(BASE_WEIGHTS[c.module] for c in available)

    contributing_factors = {
        c.module.value: round(100 * effective_weights[c.module] / total_weight, 1)
        for c in available
    }

    return FusionOutcome(
        risk_score=risk_score,
        overall_confidence=overall_confidence,
        contributing_factors=contributing_factors,
    )
