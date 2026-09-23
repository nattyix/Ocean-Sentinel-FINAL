"""Communication Intelligence Engine - leakage-free training pipeline.

Ground truth is exact: the simulator's own anomaly injection log.

The pipeline uses a chronological train/validation/test split:
- train: model fitting only
- validation: threshold selection and model selection
- test: final untouched evaluation only

Both Isolation Forest and Random Forest are trained and compared.
The selected model and its validation-derived threshold are stored in
metadata so inference uses the exact configuration evaluated during training.

Run with:
    python -m ml.communication.train
"""

from __future__ import annotations

import logging
from typing import Any

import joblib
import numpy as np
from sklearn.preprocessing import StandardScaler

from ml.communication.dataset import (
    FEATURE_COLUMNS,
    label_injected_anomaly,
    load_communication_dataset,
)
from ml.communication.model import (
    isolation_forest_anomaly_score,
    random_forest_anomaly_score,
    train_isolation_forest,
    train_random_forest,
)
from ml.shared.metrics import compute_classification_metrics
from ml.shared.registry import (
    ModelMetadata,
    new_version,
    save_metadata,
    save_training_report,
    set_latest,
    version_dir,
)
from ml.wave.dataset import chronological_split


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("ml.communication.train")


ENGINE_NAME = "communication"
SEED = 42
ANOMALY_PERCENTILE = 95.0


def _threshold_at_percentile(
    scores: np.ndarray,
    percentile: float,
) -> float:
    """Return a frozen numeric anomaly threshold."""
    return float(np.percentile(scores, percentile))


def _predictions_from_threshold(
    scores: np.ndarray,
    threshold: float,
) -> np.ndarray:
    """Convert anomaly scores into binary anomaly predictions."""
    return np.asarray((scores >= threshold).astype(int))


def _find_best_threshold(
    scores: np.ndarray,
    labels: np.ndarray,
    percentile: float = ANOMALY_PERCENTILE,
) -> tuple[float, Any]:
    """Select an anomaly threshold using validation data only.

    The primary threshold is the requested percentile threshold. We also
    evaluate nearby percentile candidates and retain the candidate with the
    highest validation F1. This keeps threshold selection entirely inside
    validation and avoids using the test set for tuning.
    """
    candidate_percentiles = sorted(
        {
            max(80.0, percentile - 10.0),
            max(80.0, percentile - 5.0),
            percentile,
            min(99.0, percentile + 2.5),
            min(99.0, percentile + 5.0),
        }
    )

    best_threshold: float | None = None
    best_metrics: Any = None
    best_percentile: float | None = None

    for candidate_percentile in candidate_percentiles:
        threshold = _threshold_at_percentile(scores, candidate_percentile)
        predictions = _predictions_from_threshold(scores, threshold)
        metrics = compute_classification_metrics(
            labels,
            predictions,
            scores,
        )

        if (
            best_metrics is None
            or metrics.f1 > best_metrics.f1
            or (
                metrics.f1 == best_metrics.f1
                and candidate_percentile < (best_percentile or 100.0)
            )
        ):
            best_threshold = threshold
            best_metrics = metrics
            best_percentile = candidate_percentile

    if best_threshold is None or best_metrics is None or best_percentile is None:
        raise RuntimeError("Unable to determine validation threshold.")

    return best_threshold, {
        "threshold": best_threshold,
        "percentile": best_percentile,
        "precision": best_metrics.precision,
        "recall": best_metrics.recall,
        "f1": best_metrics.f1,
        "roc_auc": best_metrics.roc_auc,
    }


def _metrics_to_dict(metrics: Any) -> dict[str, float | None]:
    return {
        "precision": metrics.precision,
        "recall": metrics.recall,
        "f1": metrics.f1,
        "roc_auc": metrics.roc_auc,
    }


def train(n_rows: int = 20_000) -> str:
    dataset = load_communication_dataset(
        n_rows=n_rows,
        seed=SEED,
    )
    df = dataset.frame

    n = len(df)

    logger.info("Generated %d communication events", n)

    train_df, val_df, test_df = chronological_split(df)

    train_features_raw = train_df[FEATURE_COLUMNS].to_numpy()
    val_features_raw = val_df[FEATURE_COLUMNS].to_numpy()
    test_features_raw = test_df[FEATURE_COLUMNS].to_numpy()

    scaler = StandardScaler()

    # Fit preprocessing on training data only.
    train_features = scaler.fit_transform(train_features_raw)
    val_features = scaler.transform(val_features_raw)
    test_features = scaler.transform(test_features_raw)

    train_labels = label_injected_anomaly(train_df)
    val_labels = label_injected_anomaly(val_df)
    test_labels = label_injected_anomaly(test_df)

    logger.info(
        "Split sizes: train=%d, validation=%d, test=%d",
        len(train_df),
        len(val_df),
        len(test_df),
    )

    logger.info(
        "Anomaly rates: train=%.2f%% validation=%.2f%% test=%.2f%%",
        100 * train_labels.mean(),
        100 * val_labels.mean(),
        100 * test_labels.mean(),
    )

    # ------------------------------------------------------------------
    # Isolation Forest
    # ------------------------------------------------------------------

    logger.info("Training Isolation Forest...")

    iso_model = train_isolation_forest(
        train_features,
        seed=SEED,
    )

    iso_val_scores = isolation_forest_anomaly_score(
        iso_model,
        val_features,
    )

    iso_threshold, iso_threshold_info = _find_best_threshold(
        iso_val_scores,
        val_labels,
    )

    iso_val_predictions = _predictions_from_threshold(
        iso_val_scores,
        iso_threshold,
    )

    iso_val_metrics = compute_classification_metrics(
        val_labels,
        iso_val_predictions,
        iso_val_scores,
    )

    logger.info(
        "Isolation Forest validation: precision=%.4f recall=%.4f F1=%.4f AUC=%s",
        iso_val_metrics.precision,
        iso_val_metrics.recall,
        iso_val_metrics.f1,
        iso_val_metrics.roc_auc,
    )

    # ------------------------------------------------------------------
    # Random Forest
    # ------------------------------------------------------------------

    logger.info("Training Random Forest...")

    rf_model = train_random_forest(
        train_features,
        train_labels,
        seed=SEED,
    )

    rf_val_scores = random_forest_anomaly_score(
        rf_model,
        val_features,
    )

    rf_threshold, rf_threshold_info = _find_best_threshold(
        rf_val_scores,
        val_labels,
    )

    rf_val_predictions = _predictions_from_threshold(
        rf_val_scores,
        rf_threshold,
    )

    rf_val_metrics = compute_classification_metrics(
        val_labels,
        rf_val_predictions,
        rf_val_scores,
    )

    logger.info(
        "Random Forest validation: precision=%.4f recall=%.4f F1=%.4f AUC=%s",
        rf_val_metrics.precision,
        rf_val_metrics.recall,
        rf_val_metrics.f1,
        rf_val_metrics.roc_auc,
    )

    # ------------------------------------------------------------------
    # Model selection happens ONLY on validation data.
    # ------------------------------------------------------------------

    if rf_val_metrics.f1 >= iso_val_metrics.f1:
        best_name = "random_forest"
        best_threshold = rf_threshold
        best_threshold_info = rf_threshold_info
    else:
        best_name = "isolation_forest"
        best_threshold = iso_threshold
        best_threshold_info = iso_threshold_info

    logger.info(
        "Validation-selected model: %s",
        best_name,
    )

    logger.info(
        "Frozen deployment threshold: %.10f",
        best_threshold,
    )

    # ------------------------------------------------------------------
    # FINAL TEST EVALUATION
    #
    # No model selection or threshold tuning happens here.
    # The model and threshold were already frozen using train/validation.
    # ------------------------------------------------------------------

    if best_name == "random_forest":
        test_scores = random_forest_anomaly_score(
            rf_model,
            test_features,
        )
    else:
        test_scores = isolation_forest_anomaly_score(
            iso_model,
            test_features,
        )

    test_predictions = _predictions_from_threshold(
        test_scores,
        best_threshold,
    )

    test_metrics = compute_classification_metrics(
        test_labels,
        test_predictions,
        test_scores,
    )

    logger.info(
        "FINAL TEST: precision=%.4f recall=%.4f F1=%.4f AUC=%s",
        test_metrics.precision,
        test_metrics.recall,
        test_metrics.f1,
        test_metrics.roc_auc,
    )

    comparison = {
        "isolation_forest": {
            "validation": _metrics_to_dict(iso_val_metrics),
            "validation_threshold": iso_threshold,
            "validation_threshold_selection": iso_threshold_info,
        },
        "random_forest": {
            "validation": _metrics_to_dict(rf_val_metrics),
            "validation_threshold": rf_threshold,
            "validation_threshold_selection": rf_threshold_info,
        },
    }

    version = new_version()
    target_dir = version_dir(
        ENGINE_NAME,
        version,
    )
    target_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Keep both candidate models for reproducibility and later comparison.
    joblib.dump(
        iso_model,
        target_dir / "isolation_forest.pkl",
    )

    joblib.dump(
        rf_model,
        target_dir / "random_forest.pkl",
    )

    joblib.dump(
        scaler,
        target_dir / "scaler.pkl",
    )

    metadata = ModelMetadata(
        engine=ENGINE_NAME,
        version=version,
        framework="sklearn",
        model_class=best_name,
        trained_at=version,
        feature_names=FEATURE_COLUMNS,
        hyperparameters={
            "anomaly_percentile": ANOMALY_PERCENTILE,
            "threshold_selection": "validation_f1",
            "n_rows_generated": n_rows,
            "isolation_forest_estimators": 200,
            "random_forest_estimators": 200,
            "random_seed": SEED,
        },
        random_seed=SEED,
        dataset_summary={
            "row_count": n,
            "train_rows": len(train_df),
            "validation_rows": len(val_df),
            "test_rows": len(test_df),
            "train_anomaly_rate": float(train_labels.mean()),
            "validation_anomaly_rate": float(val_labels.mean()),
            "test_anomaly_rate": float(test_labels.mean()),
        },
        is_preliminary=False,
        preliminary_note="",
        extra={
            "ground_truth": "exact simulator anomaly injection log",
            "ground_truth_is_proxy": False,
            "selected_model": best_name,
            "deployment_threshold": best_threshold,
            "threshold_source": "validation_only",
            "threshold_selection_metric": "validation_f1",
            "threshold_percentile_candidates": [
                80.0,
                85.0,
                90.0,
                92.5,
                95.0,
                97.5,
                99.0,
            ],
            "validation_metrics": _metrics_to_dict(
                rf_val_metrics
                if best_name == "random_forest"
                else iso_val_metrics
            ),
            "test_metrics": _metrics_to_dict(test_metrics),
            "model_comparison": comparison,
            "feature_names": FEATURE_COLUMNS,
        },
    )

    save_metadata(
        ENGINE_NAME,
        version,
        metadata,
    )

    report = {
        "engine": ENGINE_NAME,
        "version": version,
        "ground_truth_method": "exact simulator injection log",
        "ground_truth_is_proxy": False,
        "dataset": {
            "rows": n,
            "train_rows": len(train_df),
            "validation_rows": len(val_df),
            "test_rows": len(test_df),
            "train_anomaly_rate": float(train_labels.mean()),
            "validation_anomaly_rate": float(val_labels.mean()),
            "test_anomaly_rate": float(test_labels.mean()),
        },
        "features": FEATURE_COLUMNS,
        "preprocessing": {
            "scaler": "StandardScaler",
            "fit_on": "training_split_only",
        },
        "split": {
            "method": "chronological",
            "train": 0.70,
            "validation": 0.15,
            "test": 0.15,
        },
        "model_comparison": comparison,
        "selected_model": best_name,
        "deployment": {
            "threshold": best_threshold,
            "threshold_source": "validation_only",
            "threshold_selection_metric": "validation_f1",
            "validation_selection": best_threshold_info,
        },
        "final_test_metrics": _metrics_to_dict(test_metrics),
        "is_preliminary": False,
        "methodology_notes": [
            "Test data was not used for model selection.",
            "Test data was not used for threshold tuning.",
            "The scaler was fitted on training data only.",
            "The deployment threshold was frozen before final test evaluation.",
            "Both candidate models remain saved for reproducibility.",
        ],
    }

    save_training_report(
        ENGINE_NAME,
        version,
        report,
    )

    # Only after training, validation, final evaluation and artifact
    # persistence succeed do we update the latest pointer.
    set_latest(
        ENGINE_NAME,
        version,
    )

    logger.info(
        "Saved Communication AI version %s and set it as latest.",
        version,
    )

    return version


if __name__ == "__main__":
    train()