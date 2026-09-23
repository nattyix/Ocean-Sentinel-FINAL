"""Maps a continuous 0-1 fused risk score into the 5-tier MaritimeRisk scale.

Thresholds are a documented, explicit design choice (not learned — no
labeled data exists to learn them from, same reasoning as the fusion
weights) and are centralized here so they're easy to review/tune in one
place rather than scattered across the codebase.
"""

from __future__ import annotations

from app.schemas.fusion import MaritimeRisk

# (upper_bound_exclusive, tier) — checked in order, first match wins.
_THRESHOLDS: list[tuple[float, MaritimeRisk]] = [
    (0.2, MaritimeRisk.SAFE),
    (0.4, MaritimeRisk.LOW),
    (0.6, MaritimeRisk.MODERATE),
    (0.8, MaritimeRisk.HIGH),
]


def risk_score_to_tier(risk_score: float) -> MaritimeRisk:
    for upper_bound, tier in _THRESHOLDS:
        if risk_score < upper_bound:
            return tier
    return MaritimeRisk.CRITICAL
