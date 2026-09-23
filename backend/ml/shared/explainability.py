"""Shared explainability helpers.

Tabular models (Isolation Forest, XGBoost-style tree models) use SHAP;
the CV engine uses Grad-CAM/Score-CAM (see ml/cv/gradcam.py) since SHAP
doesn't apply naturally to convolutional image classifiers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import shap


@dataclass
class FeatureContribution:
    feature: str
    value: float
    contribution: float


def compute_shap_contributions(
    model: Any, background: np.ndarray, sample: np.ndarray, feature_names: list[str]
) -> list[FeatureContribution]:
    """Return per-feature SHAP contributions for a single sample, sorted by magnitude.

    Uses TreeExplainer when the model exposes a tree-based API (Isolation
    Forest, gradient-boosted trees); falls back to KernelExplainer
    otherwise. TreeExplainer is exact and fast; KernelExplainer is a
    model-agnostic approximation used only when necessary.

    Classifiers (e.g. RandomForestClassifier) return SHAP values shaped
    (n_samples, n_features, n_classes) — one contribution set per class —
    unlike single-output anomaly detectors (Isolation Forest) which return
    (n_samples, n_features) directly. Not handling that distinction caused
    a real shape-mismatch crash during endpoint verification; the positive
    (last) class's contributions are used for classifiers, since these
    engines only ever report binary anomaly/failure probability.
    """
    try:
        explainer = shap.TreeExplainer(model, background)
        shap_values = explainer.shap_values(sample)
    except Exception:
        explainer = shap.KernelExplainer(model.decision_function, background)
        shap_values = explainer.shap_values(sample, silent=True)

    values = np.asarray(shap_values)
    # (n_samples, n_features, n_classes) -> take the positive class, first sample
    values = values[0, :, -1] if values.ndim == 3 else values.reshape(-1)

    sample_flat = np.asarray(sample).reshape(-1)

    contributions = [
        FeatureContribution(feature=name, value=float(val), contribution=float(shap_val))
        for name, val, shap_val in zip(feature_names, sample_flat, values, strict=True)
    ]
    return sorted(contributions, key=lambda c: abs(c.contribution), reverse=True)


def top_contributing_features(
    contributions: list[FeatureContribution], k: int = 5
) -> list[dict[str, float | str]]:
    return [
        {"feature": c.feature, "value": c.value, "contribution": c.contribution}
        for c in contributions[:k]
    ]
