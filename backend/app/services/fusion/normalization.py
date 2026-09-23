"""Maps each Sprint 3 engine's raw prediction response into the common
ModuleContribution shape (0-1 risk_score + confidence) the fusion engine
operates on generically.

This is the one place that understands each engine's specific output
schema — everything downstream (fusion, aggregation, explanation) only
ever sees the normalized shape, never the four different raw schemas.
"""

from __future__ import annotations

from app.schemas.fusion import ModuleContribution, ModuleName
from app.schemas.prediction import (
    CommunicationPredictionResponse,
    CVPredictionResponse,
    GeomagneticPredictionResponse,
    WavePredictionResponse,
)

# CV risk mapping: sea-state severity implies risk even though the CV engine
# itself only outputs a classification, not a risk score directly — this is
# the one place that translation happens, documented explicitly rather than
# silently baked into the CV engine (which should stay a pure classifier).
_SEASTATE_RISK = {
    "beaufort_1": 0.1,
    "beaufort_2": 0.3,
    "beaufort_3": 0.6,
    "beaufort_4": 0.85,
}


def normalize_wave(
    response: WavePredictionResponse | None, reason: str | None = None
) -> ModuleContribution:
    if response is None:
        return ModuleContribution(
            module=ModuleName.WAVE,
            available=False,
            unavailable_reason=reason or "no input supplied",
        )

    # anomaly_score is unbounded (Isolation Forest decision function); squash to 0-1
    import math

    risk_score = 1 / (1 + math.exp(-response.anomaly_score * 5))

    return ModuleContribution(
        module=ModuleName.WAVE,
        risk_score=risk_score,
        confidence=response.confidence,
        available=True,
        is_preliminary=response.is_preliminary,
        raw_summary=(
            f"{'Anomalous' if response.is_anomaly else 'Nominal'} wave conditions "
            f"(score {response.anomaly_score:.3f})"
        ),
    )


def normalize_geomagnetic(
    response: GeomagneticPredictionResponse | None, reason: str | None = None
) -> ModuleContribution:
    if response is None:
        return ModuleContribution(
            module=ModuleName.GEOMAGNETIC,
            available=False,
            unavailable_reason=reason or "no input supplied",
        )

    tier_risk = {"normal": 0.15, "warning": 0.55, "critical": 0.9}
    risk_score = tier_risk.get(response.risk_tier, 0.5)

    return ModuleContribution(
        module=ModuleName.GEOMAGNETIC,
        risk_score=risk_score,
        confidence=response.confidence,
        available=True,
        is_preliminary=response.is_preliminary,
        raw_summary=f"Geomagnetic risk tier: {response.risk_tier}",
    )


def normalize_communication(
    response: CommunicationPredictionResponse | None, reason: str | None = None
) -> ModuleContribution:
    if response is None:
        return ModuleContribution(
            module=ModuleName.COMMUNICATION,
            available=False,
            unavailable_reason=reason or "no input supplied",
        )

    return ModuleContribution(
        module=ModuleName.COMMUNICATION,
        risk_score=response.failure_probability,
        confidence=response.confidence,
        available=True,
        is_preliminary=response.is_preliminary,
        raw_summary=(
            f"Communication health {response.health_score:.2f}, "
            f"failure probability {response.failure_probability:.2f}"
        ),
    )


def normalize_cv(
    response: CVPredictionResponse | None, reason: str | None = None
) -> ModuleContribution:
    if response is None:
        return ModuleContribution(
            module=ModuleName.CV, available=False, unavailable_reason=reason or "no image supplied"
        )

    risk_score = _SEASTATE_RISK.get(response.predicted_class, 0.5)

    return ModuleContribution(
        module=ModuleName.CV,
        risk_score=risk_score,
        confidence=response.confidence,
        available=True,
        is_preliminary=response.is_preliminary,
        raw_summary=(
            f"Sea state classified as {response.predicted_class} "
            f"({response.confidence:.0%} confidence)"
        ),
    )
