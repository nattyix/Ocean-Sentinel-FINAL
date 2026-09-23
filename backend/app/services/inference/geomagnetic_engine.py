"""Geomagnetic AI inference service."""

from __future__ import annotations

import time

import numpy as np

from app.schemas.prediction import (
    FeatureContributionOut,
    GeomagneticPredictionRequest,
    GeomagneticPredictionResponse,
)
from app.services.inference.model_loader import load_geomagnetic_bundle
from ml.geomagnetic.dataset import FEATURE_COLUMNS
from ml.geomagnetic.model import one_class_svm_anomaly_score
from ml.shared.explainability import (
    compute_shap_contributions,
    top_contributing_features,
)


def predict(request: GeomagneticPredictionRequest) -> GeomagneticPredictionResponse:
    started = time.perf_counter()

    bundle = load_geomagnetic_bundle()

    # Use the feature order stored by the trained model.
    # This prevents accidental feature-order mismatches at inference time.
    feature_names = bundle.metadata.feature_names

    if feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Geomagnetic model feature contract does not match the current "
            f"dataset feature definition. Model features: {feature_names}; "
            f"runtime features: {FEATURE_COLUMNS}"
        )

    # Keep the original physical input values separately so that
    # explanations can display meaningful values such as nT and nT/min.
    raw_values = {
        feature: float(getattr(request, feature))
        for feature in feature_names
    }

    raw = np.array(
        [[raw_values[feature] for feature in feature_names]],
        dtype=float,
    )

    # Apply the scaler fitted during training.
    scaled = bundle.scaler.transform(raw)

    # Use the registered One-Class SVM selected during validation.
    # Kp is intentionally not an inference input.
    score = float(
        one_class_svm_anomaly_score(
            bundle.one_class_svm,
            scaled,
        )[0]
    )

    # The anomaly threshold was selected using validation data only
    # during training and is stored in the registered model metadata.
    threshold = bundle.metadata.extra.get("anomaly_threshold")

    if threshold is None:
        raise ValueError(
            "Registered geomagnetic model metadata does not contain "
            "'anomaly_threshold'."
        )

    threshold = float(threshold)

    # The trained pipeline provides one validated anomaly boundary.
    # We therefore do not invent an unsupported critical threshold.
    risk_tier = "warning" if score >= threshold else "normal"

    # Bounded confidence-like score based on distance from the validated
    # anomaly boundary. This is NOT a calibrated probability.
    margin = abs(score - threshold)

    confidence = float(
        1.0 - np.exp(
            -margin / max(abs(threshold), 1.0)
        )
    )

    confidence = float(
        np.clip(confidence, 0.0, 1.0)
    )

    # Explain the same One-Class SVM used for inference.
    # SHAP operates on the scaled feature space.
    background = np.zeros_like(scaled)

    contributions = compute_shap_contributions(
        bundle.one_class_svm,
        background,
        scaled,
        feature_names,
    )

    # Return the original physical feature values while retaining
    # the SHAP contribution calculated in model space.
    ranked_features = top_contributing_features(
        contributions,
        k=5,
    )

    top_features = [
        FeatureContributionOut(
            feature=feature["feature"],
            value=raw_values[feature["feature"]],
            contribution=float(feature["contribution"]),
        )
        for feature in ranked_features
    ]

    elapsed_ms = (
        time.perf_counter() - started
    ) * 1000

    return GeomagneticPredictionResponse(
        risk_tier=risk_tier,
        anomaly_score=score,
        top_contributing_features=top_features,
        confidence=confidence,
        processing_time_ms=elapsed_ms,
        model_version=bundle.metadata.version,
        is_preliminary=bundle.metadata.is_preliminary,
        preliminary_note=bundle.metadata.preliminary_note or "",
    )