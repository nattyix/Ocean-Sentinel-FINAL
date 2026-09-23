"""Risk timeline projection.

Honesty note: none of the four Sprint 3 engines perform time-series
forecasting — the wave engine is an anomaly detector (LSTM-Autoencoder /
Isolation Forest), not a predictor of future wave states, and the same
is true for the other three. Sprint 4's brief asks for predictions at
30min/1h/6h/24h horizons, so this module provides one, but as an
explicitly documented heuristic projection (persistence with decaying
confidence toward a neutral baseline), not a trained temporal forecast.

This is intentionally conservative rather than fabricating false
precision: confidence decreases with horizon distance, and the risk
score itself regresses toward a moderate baseline the further out the
projection goes, reflecting genuine uncertainty about conditions that
far ahead rather than pretending the current snapshot holds indefinitely.

Real time-series forecasting (e.g. a trained LSTM predicting future wave
height, per the SDD's original suggestion) is documented future work,
not implemented here.
"""

from __future__ import annotations

from app.schemas.fusion import MaritimeRisk, RiskTimelinePoint
from app.services.fusion.risk_aggregator import risk_score_to_tier

_NEUTRAL_BASELINE = 0.35  # regression target — roughly the LOW/MODERATE boundary
_HORIZONS: list[tuple[str, float, float]] = [
    # (label, regression_weight_toward_baseline, confidence_multiplier)
    ("current", 0.0, 1.0),
    ("30min", 0.05, 0.9),
    ("1h", 0.12, 0.75),
    ("6h", 0.35, 0.5),
    ("24h", 0.6, 0.25),
]


def project_timeline(
    current_risk_score: float, current_confidence: float
) -> list[RiskTimelinePoint]:
    points: list[RiskTimelinePoint] = []
    for label, regression_weight, confidence_multiplier in _HORIZONS:
        projected_score = (
            current_risk_score * (1 - regression_weight) + _NEUTRAL_BASELINE * regression_weight
        )
        projected_confidence = current_confidence * confidence_multiplier

        points.append(
            RiskTimelinePoint(
                horizon=label,
                risk_score=round(projected_score, 4),
                risk_tier=risk_score_to_tier(projected_score),
                confidence=round(projected_confidence, 4),
            )
        )
    return points


def compute_trend(timeline: list[RiskTimelinePoint]) -> str:
    """Compares the 'current' and '6h' points — far enough out to reflect the
    regression-to-baseline heuristic, close enough that the 24h point's very
    low confidence doesn't dominate the trend label."""
    if len(timeline) < 2:
        return "stable"

    current = timeline[0].risk_score
    later = next((p.risk_score for p in timeline if p.horizon == "6h"), timeline[-1].risk_score)

    delta = later - current
    if delta > 0.03:
        return "worsening"
    if delta < -0.03:
        return "improving"
    return "stable"


__all__ = ["project_timeline", "compute_trend", "MaritimeRisk"]
