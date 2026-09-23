"""Shared prediction response schemas.

Every /predict/* endpoint returns prediction + confidence + explanation +
processing time + model version.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FeatureContributionOut(BaseModel):
    feature: str
    value: float
    contribution: float


class PredictionBase(BaseModel):
    confidence: float = Field(ge=0.0, le=1.0)
    processing_time_ms: float = Field(serialization_alias="processingTimeMs")
    model_version: str = Field(serialization_alias="modelVersion")
    is_preliminary: bool = Field(serialization_alias="isPreliminary")
    preliminary_note: str = Field(default="", serialization_alias="preliminaryNote")

    model_config = {"populate_by_name": True}


class WavePredictionRequest(BaseModel):
    wave_height_m: float
    dominant_wave_period_s: float
    wind_speed_mps: float
    atmospheric_pressure_hpa: float
    wave_height_rolling_mean_m: float
    wave_height_rolling_std_m: float
    wave_energy: float
    pressure_trend_hpa_per_hr: float
    wind_trend_mps_per_hr: float


class WavePredictionResponse(PredictionBase):
    is_anomaly: bool = Field(serialization_alias="isAnomaly")
    anomaly_score: float = Field(serialization_alias="anomalyScore")
    top_contributing_features: list[FeatureContributionOut] = Field(
        serialization_alias="topContributingFeatures"
    )


class GeomagneticPredictionRequest(BaseModel):
    magnetic_intensity_nt: float
    magnetic_x_nt: float
    magnetic_y_nt: float
    magnetic_z_nt: float
    magnetic_change_nt: float
    magnetic_rate_nt_per_min: float
    intensity_rolling_mean_nt: float
    intensity_rolling_std_nt: float
    intensity_deviation_from_rolling_mean_nt: float


class GeomagneticPredictionResponse(PredictionBase):
    risk_tier: str = Field(serialization_alias="riskTier")
    anomaly_score: float = Field(serialization_alias="anomalyScore")
    top_contributing_features: list[FeatureContributionOut] = Field(
        serialization_alias="topContributingFeatures"
    )


class CommunicationPredictionRequest(BaseModel):
    latency_ms: float
    packet_loss_pct: float
    signal_strength_dbm: float
    dropout_duration_s: float
    reliability_score: float
    rolling_dropout_rate: float
    message_interval_s: float | None = None
    message_interval_deviation_s: float | None = None


class CommunicationPredictionResponse(PredictionBase):
    health_score: float = Field(serialization_alias="healthScore")
    failure_probability: float = Field(serialization_alias="failureProbability")
    is_anomaly: bool = Field(serialization_alias="isAnomaly")
    top_contributing_features: list[FeatureContributionOut] = Field(
        serialization_alias="topContributingFeatures"
    )


class CVPredictionResponse(PredictionBase):
    predicted_class: str = Field(
        serialization_alias="predictedClass"
    )

    probability_distribution: dict[str, float] = Field(
        serialization_alias="probabilityDistribution"
    )

    gradcam_heatmap_base64: str = Field(
        serialization_alias="gradcamHeatmapBase64"
    )

    image_quality: dict[str, Any] = Field(
        serialization_alias="imageQuality"
    )

    ood_score: float = Field(
        serialization_alias="oodScore"
    )

    ood_status: str = Field(
        serialization_alias="oodStatus"
    )

    ood_nearest_class: str = Field(
        serialization_alias="oodNearestClass"
    )


class ModelNotTrainedResponse(BaseModel):
    detail: str
    extra: dict[str, Any] = Field(default_factory=dict)