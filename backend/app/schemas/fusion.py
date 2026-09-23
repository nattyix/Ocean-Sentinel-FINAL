"""Fusion Intelligence Engine schemas.

Defines the contract for combining the four Sprint 3 engines' outputs
into one maritime risk assessment.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class MaritimeRisk(StrEnum):
    SAFE = "SAFE"
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ModuleName(StrEnum):
    WAVE = "wave"
    CV = "cv"
    GEOMAGNETIC = "geomagnetic"
    COMMUNICATION = "communication"


class ModuleContribution(BaseModel):
    module: ModuleName
    risk_score: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    available: bool
    unavailable_reason: str | None = None
    is_preliminary: bool = False
    raw_summary: str = ""

    model_config = {"populate_by_name": True}


class FusionPredictRequest(BaseModel):
    """All fields are optional so Fusion can gracefully degrade when
    module input is unavailable.
    """

    wave: dict[str, Any] | None = None
    geomagnetic: dict[str, Any] | None = None
    communication: dict[str, Any] | None = None
    cv_image_base64: str | None = None


class RiskTimelinePoint(BaseModel):
    horizon: Literal["current", "30min", "1h", "6h", "24h"]
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_tier: MaritimeRisk
    confidence: float = Field(ge=0.0, le=1.0)


class Recommendation(BaseModel):
    action: str
    linked_evidence: list[str]
    priority: Literal["info", "advisory", "urgent"]


class FusionExplanation(BaseModel):
    contributing_factors: dict[str, float]
    reasoning: list[str]


class FusionConsistency(BaseModel):
    """Cross-modal consistency diagnostic.

    Describes how closely the available module risk scores agree.
    This is a diagnostic signal and does not replace the existing
    weighted-confidence fusion risk score.
    """

    consistency_score: float = Field(
        ge=0.0,
        le=1.0,
        serialization_alias="consistencyScore",
    )
    consistency_level: str = Field(
        serialization_alias="consistencyLevel",
    )
    available_modules: list[str] = Field(
        serialization_alias="availableModules",
    )
    risk_scores: dict[str, float] = Field(
        serialization_alias="riskScores",
    )
    highest_risk_module: str | None = Field(
        default=None,
        serialization_alias="highestRiskModule",
    )
    lowest_risk_module: str | None = Field(
        default=None,
        serialization_alias="lowestRiskModule",
    )
    risk_score_range: float = Field(
        ge=0.0,
        le=1.0,
        serialization_alias="riskScoreRange",
    )
    standard_deviation: float = Field(
        ge=0.0,
        le=1.0,
        serialization_alias="standardDeviation",
    )
    disagreement_modules: list[str] = Field(
        default_factory=list,
        serialization_alias="disagreementModules",
    )

    model_config = {"populate_by_name": True}


class FusionResult(BaseModel):
    overall_risk: MaritimeRisk = Field(
        serialization_alias="overallRisk"
    )
    overall_confidence: float = Field(
        ge=0.0,
        le=1.0,
        serialization_alias="overallConfidence",
    )
    risk_score: float = Field(
        ge=0.0,
        le=1.0,
        serialization_alias="riskScore",
    )
    risk_trend: Literal["improving", "stable", "worsening"] = Field(
        serialization_alias="riskTrend"
    )
    contributing_factors: dict[str, float] = Field(
        serialization_alias="contributingFactors"
    )
    reasoning: list[str]
    recommendations: list[Recommendation]
    affected_modules: list[ModuleName] = Field(
        serialization_alias="affectedModules"
    )
    module_details: list[ModuleContribution] = Field(
        serialization_alias="moduleDetails"
    )
    consistency: FusionConsistency
    risk_timeline: list[RiskTimelinePoint] = Field(
        serialization_alias="riskTimeline"
    )
    prediction_timestamp: datetime = Field(
        serialization_alias="predictionTimestamp"
    )
    fusion_latency_ms: float = Field(
        serialization_alias="fusionLatencyMs"
    )
    fusion_strategy: str = Field(
        default="weighted_confidence_fusion",
        serialization_alias="fusionStrategy",
    )

    model_config = {"populate_by_name": True}