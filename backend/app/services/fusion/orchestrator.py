"""Fusion Service orchestrator — ties together all fusion sub-services.

Calls each Sprint 3 engine, gracefully handling missing input or an
untrained model as "module unavailable" rather than failing the whole
request.

The orchestrator:
1. Collects normalized module contributions.
2. Calculates the existing weighted-confidence fusion risk.
3. Calculates cross-modal consistency as a separate diagnostic signal.
4. Generates explanations, recommendations, timeline, and trend.
5. Returns one FusionResult.

The existing weighted-confidence fusion calculation is not modified by
the consistency analysis.
"""

from __future__ import annotations

import base64
import binascii
import time
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from app.schemas.fusion import (
    FusionConsistency,
    FusionPredictRequest,
    FusionResult,
    ModuleContribution,
)
from app.schemas.prediction import (
    CommunicationPredictionRequest,
    GeomagneticPredictionRequest,
    WavePredictionRequest,
)
from app.services.fusion import normalization
from app.services.fusion.consistency import calculate_consistency
from app.services.fusion.engine import fuse
from app.services.fusion.explanation import build_reasoning
from app.services.fusion.recommendation import build_recommendations
from app.services.fusion.risk_aggregator import risk_score_to_tier
from app.services.fusion.timeline import compute_trend, project_timeline
from app.services.inference import (
    communication_engine,
    cv_engine,
    geomagnetic_engine,
    wave_engine,
)
from app.services.inference.model_loader import ModelNotTrainedError


def _get_wave_contribution(payload: dict[str, Any] | None) -> ModuleContribution:
    if payload is None:
        return normalization.normalize_wave(
            None,
            reason="no input supplied",
        )

    try:
        request = WavePredictionRequest(**payload)
        response = wave_engine.predict(request)
        return normalization.normalize_wave(response)

    except ModelNotTrainedError:
        return normalization.normalize_wave(
            None,
            reason="model not trained",
        )

    except (TypeError, ValueError) as exc:
        return normalization.normalize_wave(
            None,
            reason=f"invalid input: {exc}",
        )


def _get_geomagnetic_contribution(
    payload: dict[str, Any] | None,
) -> ModuleContribution:
    if payload is None:
        return normalization.normalize_geomagnetic(
            None,
            reason="no input supplied",
        )

    try:
        request = GeomagneticPredictionRequest(**payload)
        response = geomagnetic_engine.predict(request)
        return normalization.normalize_geomagnetic(response)

    except ModelNotTrainedError:
        return normalization.normalize_geomagnetic(
            None,
            reason="model not trained",
        )

    except (TypeError, ValueError) as exc:
        return normalization.normalize_geomagnetic(
            None,
            reason=f"invalid input: {exc}",
        )


def _get_communication_contribution(
    payload: dict[str, Any] | None,
) -> ModuleContribution:
    if payload is None:
        return normalization.normalize_communication(
            None,
            reason="no input supplied",
        )

    try:
        request = CommunicationPredictionRequest(**payload)
        response = communication_engine.predict(request)
        return normalization.normalize_communication(response)

    except ModelNotTrainedError:
        return normalization.normalize_communication(
            None,
            reason="model not trained",
        )

    except (TypeError, ValueError) as exc:
        return normalization.normalize_communication(
            None,
            reason=f"invalid input: {exc}",
        )


def _get_cv_contribution(
    image_base64: str | None,
) -> ModuleContribution:
    if image_base64 is None:
        return normalization.normalize_cv(
            None,
            reason="no image supplied",
        )

    try:
        image_bytes = base64.b64decode(
            image_base64,
            validate=True,
        )
        response = cv_engine.predict(image_bytes)
        return normalization.normalize_cv(response)

    except ModelNotTrainedError:
        return normalization.normalize_cv(
            None,
            reason="model not trained",
        )

    except (binascii.Error, ValueError) as exc:
        return normalization.normalize_cv(
            None,
            reason=f"invalid image data: {exc}",
        )


def run_fusion(request: FusionPredictRequest) -> FusionResult:
    started = time.perf_counter()

    contributions = [
        _get_wave_contribution(request.wave),
        _get_geomagnetic_contribution(request.geomagnetic),
        _get_communication_contribution(request.communication),
        _get_cv_contribution(request.cv_image_base64),
    ]

    # Existing weighted-confidence fusion.
    # Cross-modal consistency is intentionally calculated separately so
    # that it does not alter the established fusion risk score.
    outcome = fuse(contributions)

    # Calculate consistency independently from the fusion risk.
    consistency_result = calculate_consistency(contributions)

    # Convert the internal dataclass into the Pydantic response schema.
    consistency = FusionConsistency.model_validate(
        asdict(consistency_result)
    )

    overall_risk = risk_score_to_tier(outcome.risk_score)

    reasoning = build_reasoning(
        contributions,
        overall_risk,
        outcome.contributing_factors,
        consistency,
    )

    recommendations = build_recommendations(
        contributions,
        overall_risk,
    )

    timeline = project_timeline(
        outcome.risk_score,
        outcome.overall_confidence,
    )

    trend = compute_trend(timeline)

    affected_modules = [
        c.module
        for c in contributions
        if c.available and (c.risk_score or 0) >= 0.6
    ]

    elapsed_ms = (time.perf_counter() - started) * 1000

    return FusionResult(
        overall_risk=overall_risk,
        overall_confidence=outcome.overall_confidence,
        risk_score=outcome.risk_score,
        risk_trend=trend,
        contributing_factors=outcome.contributing_factors,
        reasoning=reasoning,
        recommendations=recommendations,
        affected_modules=affected_modules,
        module_details=contributions,
        consistency=consistency,
        risk_timeline=timeline,
        prediction_timestamp=datetime.now(UTC),
        fusion_latency_ms=elapsed_ms,
    )