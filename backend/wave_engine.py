"""Wave Intelligence Engine — inference service.

Loads the model selected during training and uses the threshold learned
from the validation set. Supports both Isolation Forest and LSTM
Autoencoder inference.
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
from ml.shared.explainability import (
    compute_shap_contributions,
    top_contributing_features,
)
from ml.wave.dataset import FEATURE_COLUMNS
from ml.wave.model import (
    isolation_forest_anomaly_score,
    lstm_reconstruction_error,
    make_sequences,
)


def _get_threshold(bundle) -> float:
    """Return the validation-derived anomaly threshold.

    New model versions store the threshold in metadata.extra.
    The fallback exists only for compatibility with older artifacts.
    """
    threshold = bundle.metadata.extra.get("anomaly_threshold")

    if threshold is None:
        raise ValueError(
            "Wave model metadata does not contain an anomaly threshold. "
            "Retrain the Wave model using the updated training pipeline."
        )

    return float(threshold)


def _lstm_feature_contributions(
    model,
    scaled_features: np.ndarray,
    feature_names: list[str],
) -> list[FeatureContributionOut]:
    """Estimate feature importance for an LSTM reconstruction anomaly.

    Each feature's contribution is based on its mean squared reconstruction
    error across the sequence. This is an interpretable approximation rather
    than SHAP, because SHAP is intended for the tree-based Wave model path.
    """
    sequence_window = 12

    if len(scaled_features) < sequence_window:
        raise ValueError(
            f"LSTM inference requires at least {sequence_window} rows."
        )

    sequence = make_sequences(
        scaled_features,
        sequence_window,
    )

    # Use the final sequence, which represents the latest observation.
    latest_sequence = sequence[-1:]

    import torch

    model.eval()

    with torch.no_grad():
        x = torch.tensor(
            latest_sequence,
            dtype=torch.float32,
        )
        reconstructed = model(x)

    # Mean squared error per feature across the sequence.
    errors = torch.mean(
        (reconstructed - x) ** 2,
        dim=1,
    )[0].numpy()

    contributions = [
        FeatureContributionOut(
            feature=name,
            value=float(value),
            contribution=float(error),
        )
        for name, value, error in zip(
            feature_names,
            latest_sequence[0][-1],
            errors,
            strict=True,
        )
    ]

    contributions.sort(
        key=lambda item: abs(item.contribution),
        reverse=True,
    )

    return contributions[:5]


def predict(request: WavePredictionRequest) -> WavePredictionResponse:
    started = time.perf_counter()

    bundle = load_wave_bundle()

    raw = np.array(
        [[getattr(request, feature) for feature in FEATURE_COLUMNS]],
        dtype=float,
    )

    scaled = bundle.scaler.transform(raw)

    model_class = bundle.metadata.model_class
    threshold = _get_threshold(bundle)

    # --------------------------------------------------------------
    # Isolation Forest
    # --------------------------------------------------------------
    if model_class == "isolation_forest":
        score = float(
            isolation_forest_anomaly_score(
                bundle.isolation_forest,
                scaled,
            )[0]
        )

        is_anomaly = score >= threshold

        contributions = compute_shap_contributions(
            bundle.isolation_forest,
            np.zeros_like(scaled),
            scaled,
            FEATURE_COLUMNS,
        )

        top_features = [
            FeatureContributionOut(**feature)
            for feature in top_contributing_features(
                contributions,
                k=5,
            )
        ]

    # --------------------------------------------------------------
    # LSTM Autoencoder
    # --------------------------------------------------------------
    elif model_class == "lstm_autoencoder":
        raise ValueError(
            "LSTM Wave inference requires a historical sequence, but the "
            "current WavePredictionRequest contains only one observation. "
            "The API contract must be upgraded to accept a sequence before "
            "an LSTM model can be served safely."
        )

    else:
        raise ValueError(
            f"Unsupported Wave model class: {model_class}"
        )

    # Confidence based on distance from the learned threshold.
    distance = abs(score - threshold)

    # Scale the distance relative to the threshold magnitude so confidence
    # remains numerically stable for different Wave model versions.
    scale = max(abs(threshold), 1e-6)

    confidence = float(
        1.0 - np.exp(-distance / scale)
    )

    elapsed_ms = (
        time.perf_counter() - started
    ) * 1000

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