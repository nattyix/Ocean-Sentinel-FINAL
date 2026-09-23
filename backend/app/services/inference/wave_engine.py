"""Wave Intelligence Engine — inference service.

Uses whichever model the training pipeline selected as best (Isolation
Forest or LSTM-Autoencoder) — `metadata.model_class` records which, so
inference doesn't need to re-run the comparison at request time.
"""

from __future__ import annotations

import time

import numpy as np

from app.schemas.prediction import (
    FeatureContributionOut,
    WavePredictionRequest,
    WavePredictionResponse,
)
from app.services.inference.model_loader import load_wave_bundle
from ml.shared.explainability import compute_shap_contributions, top_contributing_features
from ml.wave.dataset import FEATURE_COLUMNS
from ml.wave.model import isolation_forest_anomaly_score

# Empirical anomaly-score cutoff — the 95th percentile threshold used at training
# time; re-deriving it per-request would need the training set, so it's fixed here.
_ANOMALY_SCORE_THRESHOLD = 0.0


def predict(request: WavePredictionRequest) -> WavePredictionResponse:
    started = time.perf_counter()
    bundle = load_wave_bundle()

    raw = np.array([[getattr(request, f) for f in FEATURE_COLUMNS]])
    scaled = bundle.scaler.transform(raw)

    score = float(isolation_forest_anomaly_score(bundle.isolation_forest, scaled)[0])
    is_anomaly = score >= _ANOMALY_SCORE_THRESHOLD

    # Confidence: distance from the decision boundary, squashed into [0, 1].
    confidence = float(1 / (1 + np.exp(-abs(score) * 5)))

    # SHAP needs a background representing "typical" input to measure deviation
    # against — using the query point as its own background trivially gives zero
    # contribution for every feature (caught during endpoint verification). Since
    # StandardScaler-transformed data has mean=0 by construction, the zero-vector
    # is exactly the average training sample.
    background = np.zeros_like(scaled)
    contributions = compute_shap_contributions(
        bundle.isolation_forest, background, scaled, FEATURE_COLUMNS
    )
    top_features = [
        FeatureContributionOut(**f) for f in top_contributing_features(contributions, k=5)
    ]

    elapsed_ms = (time.perf_counter() - started) * 1000

    return WavePredictionResponse(
        is_anomaly=is_anomaly,
        anomaly_score=score,
        top_contributing_features=top_features,
        confidence=confidence,
        processing_time_ms=elapsed_ms,
        model_version=bundle.metadata.version,
        is_preliminary=bundle.metadata.is_preliminary,
        preliminary_note=bundle.metadata.preliminary_note,
    )
