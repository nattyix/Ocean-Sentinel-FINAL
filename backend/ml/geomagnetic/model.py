"""Geomagnetic anomaly detection models: Isolation Forest and One-Class SVM.

Both are lightweight, CPU-fast, and well-suited to the sub-second inference
requirement for a REST endpoint — unlike the wave engine, no deep-learning
candidate is included here since Kp-index storms are well-characterized by
simple tabular anomaly detection and a second heavy architecture wouldn't
add real comparison value for this pillar.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM


def train_isolation_forest(
    features: np.ndarray, contamination: float = 0.1, seed: int = 42
) -> IsolationForest:
    model = IsolationForest(contamination=contamination, random_state=seed, n_estimators=200)
    model.fit(features)
    return model


def train_one_class_svm(features: np.ndarray, nu: float = 0.1) -> OneClassSVM:
    model = OneClassSVM(kernel="rbf", nu=nu, gamma="scale")
    model.fit(features)
    return model


def isolation_forest_anomaly_score(model: IsolationForest, features: np.ndarray) -> np.ndarray:
    return np.asarray(-model.decision_function(features))


def one_class_svm_anomaly_score(model: OneClassSVM, features: np.ndarray) -> np.ndarray:
    return np.asarray(-model.decision_function(features))


def risk_tier_from_score(score: float, warning_threshold: float, critical_threshold: float) -> str:
    if score >= critical_threshold:
        return "critical"
    if score >= warning_threshold:
        return "warning"
    return "normal"
