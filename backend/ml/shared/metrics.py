"""Shared evaluation metrics for tabular anomaly-detection models.

Wraps scikit-learn's metrics with small conveniences (handling the
all-one-class edge case that's common with rare-anomaly evaluation
sets) so each engine's training script doesn't reimplement this.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.metrics import (
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
    roc_auc_score,
)


@dataclass
class RegressionMetrics:
    mae: float
    rmse: float


@dataclass
class ClassificationMetrics:
    precision: float
    recall: float
    f1: float
    roc_auc: float | None  # None when the eval set has only one class


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> RegressionMetrics:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(mean_squared_error(y_true, y_pred) ** 0.5)
    return RegressionMetrics(mae=mae, rmse=rmse)


def threshold_at_percentile(scores: np.ndarray, percentile: float) -> np.ndarray:
    """Binary predictions: 1 where `scores` is at or above the given percentile cutoff.

    Shared across all three tabular training pipelines — was duplicated
    identically in each `train.py` before being consolidated here.
    """
    cutoff = np.percentile(scores, percentile)
    return np.asarray((scores >= cutoff).astype(int))


def compute_classification_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, y_score: np.ndarray | None = None
) -> ClassificationMetrics:
    precision = float(precision_score(y_true, y_pred, zero_division=0))
    recall = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))

    roc_auc: float | None = None
    if y_score is not None and len(np.unique(y_true)) > 1:
        roc_auc = float(roc_auc_score(y_true, y_score))

    return ClassificationMetrics(precision=precision, recall=recall, f1=f1, roc_auc=roc_auc)
