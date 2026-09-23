"""Communication anomaly detection models: Isolation Forest and Random Forest.

Unique among the four engines: because the simulator generates exact
ground-truth anomaly labels (not a proxy), a supervised classifier
(Random Forest) is a fair comparison here, unlike the wave/geomagnetic
engines where only unsupervised methods make sense.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier


def train_isolation_forest(
    features: np.ndarray, contamination: float = 0.05, seed: int = 42
) -> IsolationForest:
    model = IsolationForest(contamination=contamination, random_state=seed, n_estimators=200)
    model.fit(features)
    return model


def isolation_forest_anomaly_score(model: IsolationForest, features: np.ndarray) -> np.ndarray:
    return np.asarray(-model.decision_function(features))


def train_random_forest(
    features: np.ndarray, labels: np.ndarray, seed: int = 42
) -> RandomForestClassifier:
    model = RandomForestClassifier(n_estimators=200, random_state=seed, class_weight="balanced")
    model.fit(features, labels)
    return model


def random_forest_anomaly_score(model: RandomForestClassifier, features: np.ndarray) -> np.ndarray:
    """Probability of the positive (anomaly) class."""
    return np.asarray(model.predict_proba(features)[:, 1])


def health_score_from_reliability(reliability_score: float) -> float:
    """Communication Health Score is just the reliability score, surfaced under the
    Sprint 3 brief's naming — kept as a thin alias rather than a second computation
    so the two never drift out of sync."""
    return reliability_score
