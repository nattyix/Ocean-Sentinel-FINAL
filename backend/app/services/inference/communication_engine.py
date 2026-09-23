"""Communication Intelligence Engine — inference service."""

from __future__ import annotations

import time

import numpy as np

from app.schemas.prediction import (
    CommunicationPredictionRequest,
    CommunicationPredictionResponse,
    FeatureContributionOut,
)
from app.services.inference.model_loader import load_communication_bundle
from ml.communication.dataset import FEATURE_COLUMNS
from ml.communication.model import (
    health_score_from_reliability,
    isolation_forest_anomaly_score,
    random_forest_anomaly_score,
)
from ml.shared.explainability import (
    compute_shap_contributions,
    top_contributing_features,
)


NOMINAL_MESSAGE_INTERVAL_S = 600.0


def predict(request: CommunicationPredictionRequest) -> CommunicationPredictionResponse:
    started = time.perf_counter()
    bundle = load_communication_bundle()

    message_interval_s = (
        NOMINAL_MESSAGE_INTERVAL_S
        if request.message_interval_s is None
        else request.message_interval_s
    )

    message_interval_deviation_s = (
        abs(message_interval_s - NOMINAL_MESSAGE_INTERVAL_S)
        if request.message_interval_deviation_s is None
        else request.message_interval_deviation_s
    )

    values = {
        "latency_ms": request.latency_ms,
        "packet_loss_pct": request.packet_loss_pct,
        "signal_strength_dbm": request.signal_strength_dbm,
        "dropout_duration_s": request.dropout_duration_s,
        "reliability_score": request.reliability_score,
        "rolling_dropout_rate": request.rolling_dropout_rate,
        "message_interval_s": message_interval_s,
        "message_interval_deviation_s": message_interval_deviation_s,
    }

    raw = np.array([[values[f] for f in FEATURE_COLUMNS]], dtype=float)
    scaled = bundle.scaler.transform(raw)

    selected_model = bundle.metadata.extra.get("selected_model")
    deployment_threshold = bundle.metadata.extra.get("deployment_threshold")

    if selected_model is None:
        raise ValueError(
            "Communication model metadata is missing selected_model."
        )

    if deployment_threshold is None:
        raise ValueError(
            "Communication model metadata is missing deployment_threshold."
        )

    deployment_threshold = float(deployment_threshold)

    if selected_model == "random_forest":
        failure_probability = float(
            random_forest_anomaly_score(bundle.random_forest, scaled)[0]
        )

        is_anomaly = failure_probability >= deployment_threshold

        background = np.zeros_like(scaled)
        contributions = compute_shap_contributions(
            bundle.random_forest,
            background,
            scaled,
            FEATURE_COLUMNS,
        )

        confidence = float(max(failure_probability, 1.0 - failure_probability))

    elif selected_model == "isolation_forest":
        anomaly_score = float(
            isolation_forest_anomaly_score(bundle.isolation_forest, scaled)[0]
        )

        is_anomaly = anomaly_score >= deployment_threshold

        background = np.zeros_like(scaled)
        contributions = compute_shap_contributions(
            bundle.isolation_forest,
            background,
            scaled,
            FEATURE_COLUMNS,
        )

        failure_probability = float(
            np.clip(
                0.5 + 0.5 * (anomaly_score - deployment_threshold),
                0.0,
                1.0,
            )
        )

        confidence = float(
            np.clip(
                abs(anomaly_score - deployment_threshold) + 0.5,
                0.0,
                1.0,
            )
        )

    else:
        raise ValueError(
            f"Unsupported communication selected_model: {selected_model}"
        )

    top_features = [
        FeatureContributionOut(**feature)
        for feature in top_contributing_features(contributions, k=5)
    ]

    elapsed_ms = (time.perf_counter() - started) * 1000

    return CommunicationPredictionResponse(
        health_score=health_score_from_reliability(
            request.reliability_score
        ),
        failure_probability=failure_probability,
        is_anomaly=is_anomaly,
        top_contributing_features=top_features,
        confidence=confidence,
        processing_time_ms=elapsed_ms,
        model_version=bundle.metadata.version,
        is_preliminary=bundle.metadata.is_preliminary,
        preliminary_note=bundle.metadata.preliminary_note,
    )