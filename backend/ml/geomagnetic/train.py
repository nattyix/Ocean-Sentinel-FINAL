"""Geomagnetic Intelligence Engine — training pipeline.

Trains and compares Isolation Forest and One-Class SVM using:

    Model inputs:
        Real BOU (Boulder) 1-minute geomagnetic observatory measurements.

    Ground truth:
        NOAA planetary Kp-index storm scale.

Kp is used only for ground-truth labels and is deliberately excluded
from FEATURE_COLUMNS to prevent target leakage.

The validation split is used for anomaly-threshold selection and model
selection. The test split remains untouched until final evaluation.

Run with:
    python -m ml.geomagnetic.train
"""

from __future__ import annotations

import logging

import joblib
import numpy as np
from sklearn.preprocessing import StandardScaler

from ml.geomagnetic.dataset import (
    FEATURE_COLUMNS,
    label_kp_storm,
    load_geomagnetic_dataset,
)
from ml.geomagnetic.model import (
    isolation_forest_anomaly_score,
    one_class_svm_anomaly_score,
    train_isolation_forest,
    train_one_class_svm,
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

logger = logging.getLogger("ml.geomagnetic.train")


ENGINE_NAME = "geomagnetic"
SEED = 42
ANOMALY_PERCENTILE = 90


def _threshold_from_validation(scores: np.ndarray) -> float:
    """Determine anomaly threshold using validation scores only."""

    return float(np.percentile(scores, ANOMALY_PERCENTILE))


def _predictions_from_threshold(
    scores: np.ndarray,
    threshold: float,
) -> np.ndarray:
    """Convert anomaly scores into binary anomaly predictions."""

    return (scores >= threshold).astype(int)


def train() -> str:
    # ------------------------------------------------------------------
    # 1. Load the real 2023 geomagnetic dataset
    # ------------------------------------------------------------------
    dataset = load_geomagnetic_dataset()

    df = dataset.frame
    n_rows = len(df)

    if n_rows == 0:
        raise ValueError("Geomagnetic dataset is empty.")

    logger.info(
        "Loaded %d cleaned geomagnetic observations.",
        n_rows,
    )

    logger.info(
        "Storm observations: %d (%.3f%%)",
        int((df["storm_label"] == 1).sum()),
        float((df["storm_label"] == 1).mean() * 100),
    )

    # ------------------------------------------------------------------
    # 2. Chronological train / validation / test split
    # ------------------------------------------------------------------
    train_df, val_df, test_df = chronological_split(df)

    logger.info(
        "Split: train=%d val=%d test=%d",
        len(train_df),
        len(val_df),
        len(test_df),
    )

    # ------------------------------------------------------------------
    # 3. Preprocessing
    #
    # IMPORTANT:
    # StandardScaler is fitted ONLY on the training data.
    # Validation and test data use the train-fitted scaler.
    # ------------------------------------------------------------------
    scaler = StandardScaler()

    train_features = scaler.fit_transform(
        train_df[FEATURE_COLUMNS].to_numpy()
    )

    val_features = scaler.transform(
        val_df[FEATURE_COLUMNS].to_numpy()
    )

    test_features = scaler.transform(
        test_df[FEATURE_COLUMNS].to_numpy()
    )

    # ------------------------------------------------------------------
    # 4. Independent NOAA Kp ground truth
    #
    # Kp is NOT part of FEATURE_COLUMNS.
    # ------------------------------------------------------------------
    val_storm_labels = (
        label_kp_storm(val_df) > 0
    ).astype(int)

    test_storm_labels = (
        label_kp_storm(test_df) > 0
    ).astype(int)

    logger.info(
        "Validation storm observations: %d",
        int(val_storm_labels.sum()),
    )

    logger.info(
        "Test storm observations: %d",
        int(test_storm_labels.sum()),
    )

    # ------------------------------------------------------------------
    # 5. Train Isolation Forest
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

    iso_threshold = _threshold_from_validation(
        iso_val_scores
    )

    iso_val_pred = _predictions_from_threshold(
        iso_val_scores,
        iso_threshold,
    )

    iso_val_metrics = compute_classification_metrics(
        val_storm_labels,
        iso_val_pred,
        iso_val_scores,
    )

    # Test evaluation happens only after threshold selection.
    iso_test_scores = isolation_forest_anomaly_score(
        iso_model,
        test_features,
    )

    iso_test_pred = _predictions_from_threshold(
        iso_test_scores,
        iso_threshold,
    )

    iso_test_metrics = compute_classification_metrics(
        test_storm_labels,
        iso_test_pred,
        iso_test_scores,
    )

    # ------------------------------------------------------------------
    # 6. Train One-Class SVM
    # ------------------------------------------------------------------
    logger.info("Training One-Class SVM...")

    svm_model = train_one_class_svm(
        train_features,
    )

    svm_val_scores = one_class_svm_anomaly_score(
        svm_model,
        val_features,
    )

    svm_threshold = _threshold_from_validation(
        svm_val_scores
    )

    svm_val_pred = _predictions_from_threshold(
        svm_val_scores,
        svm_threshold,
    )

    svm_val_metrics = compute_classification_metrics(
        val_storm_labels,
        svm_val_pred,
        svm_val_scores,
    )

    # Test evaluation happens only after threshold selection.
    svm_test_scores = one_class_svm_anomaly_score(
        svm_model,
        test_features,
    )

    svm_test_pred = _predictions_from_threshold(
        svm_test_scores,
        svm_threshold,
    )

    svm_test_metrics = compute_classification_metrics(
        test_storm_labels,
        svm_test_pred,
        svm_test_scores,
    )

    # ------------------------------------------------------------------
    # 7. Model comparison
    #
    # Selection uses VALIDATION F1 only.
    # TEST remains the final held-out evaluation.
    # ------------------------------------------------------------------
    comparison = {
        "isolation_forest": {
            "validation": {
                "precision": iso_val_metrics.precision,
                "recall": iso_val_metrics.recall,
                "f1": iso_val_metrics.f1,
                "roc_auc": iso_val_metrics.roc_auc,
            },
            "test": {
                "precision": iso_test_metrics.precision,
                "recall": iso_test_metrics.recall,
                "f1": iso_test_metrics.f1,
                "roc_auc": iso_test_metrics.roc_auc,
            },
            "validation_threshold": iso_threshold,
        },
        "one_class_svm": {
            "validation": {
                "precision": svm_val_metrics.precision,
                "recall": svm_val_metrics.recall,
                "f1": svm_val_metrics.f1,
                "roc_auc": svm_val_metrics.roc_auc,
            },
            "test": {
                "precision": svm_test_metrics.precision,
                "recall": svm_test_metrics.recall,
                "f1": svm_test_metrics.f1,
                "roc_auc": svm_test_metrics.roc_auc,
            },
            "validation_threshold": svm_threshold,
        },
    }

    if iso_val_metrics.f1 >= svm_val_metrics.f1:
        best_name = "isolation_forest"
        best_threshold = iso_threshold
    else:
        best_name = "one_class_svm"
        best_threshold = svm_threshold

    logger.info("Comparison: %s", comparison)

    logger.info(
        "Selected model using validation F1: %s",
        best_name,
    )

    logger.info(
        "Selected validation-derived anomaly threshold: %.6f",
        best_threshold,
    )

    # ------------------------------------------------------------------
    # 8. Create model version and save artifacts
    # ------------------------------------------------------------------
    version = new_version()

    target_dir = version_dir(
        ENGINE_NAME,
        version,
    )

    target_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        iso_model,
        target_dir / "isolation_forest.pkl",
    )

    joblib.dump(
        svm_model,
        target_dir / "one_class_svm.pkl",
    )

    joblib.dump(
        scaler,
        target_dir / "scaler.pkl",
    )

    # ------------------------------------------------------------------
    # 9. Save model metadata
    # ------------------------------------------------------------------
    metadata = ModelMetadata(
        engine=ENGINE_NAME,
        version=version,
        framework="sklearn",
        model_class=best_name,
        trained_at=version,
        feature_names=FEATURE_COLUMNS,
        hyperparameters={
            "anomaly_percentile": ANOMALY_PERCENTILE,
            "threshold_source": "validation_only",
        },
        random_seed=SEED,
        dataset_summary={
            "row_count": n_rows,
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
            "source": "BOU definitive 1-minute 2023",
            "ground_truth_source": "NOAA planetary Kp",
            "storm_threshold_kp": 5.0,
        },
        is_preliminary=False,
        preliminary_note=None,
        extra={
            "selected_model": best_name,
            "anomaly_threshold": best_threshold,
            "threshold_source": "validation_only",
            "threshold_percentile": ANOMALY_PERCENTILE,
            "isolation_forest_threshold": iso_threshold,
            "one_class_svm_threshold": svm_threshold,
            "validation_model_selection_metric": "f1",
            "ground_truth": (
                "NOAA planetary Kp-index storm scale: "
                "Kp>=5 minor storm-or-greater, "
                "Kp>=7 severe storm"
            ),
            "data_source": (
                "Boulder (BOU) definitive 1-minute "
                "geomagnetic observatory data"
            ),
        },
    )

    save_metadata(
        ENGINE_NAME,
        version,
        metadata,
    )

    # ------------------------------------------------------------------
    # 10. Save training/evaluation report
    # ------------------------------------------------------------------
    report = {
        "engine": ENGINE_NAME,
        "version": version,
        "ground_truth_method": (
            "NOAA planetary Kp-index storm scale "
            "(Kp>=5 minor storm-or-greater, "
            "Kp>=7 severe storm)"
        ),
        "data_source": (
            "BOU definitive 1-minute geomagnetic "
            "observatory measurements, 2023"
        ),
        "feature_columns": FEATURE_COLUMNS,
        "target_column": "storm_label",
        "target_leakage_prevention": (
            "Kp is used only for ground truth and "
            "is excluded from model features."
        ),
        "thresholding": {
            "method": "percentile",
            "percentile": ANOMALY_PERCENTILE,
            "source": "validation_only",
        },
        "model_selection": {
            "metric": "validation_f1",
            "selected_model": best_name,
        },
        "model_comparison": comparison,
        "best_model": best_name,
        "selected_anomaly_threshold": best_threshold,
        "is_preliminary": False,
    }

    save_training_report(
        ENGINE_NAME,
        version,
        report,
    )

    # ------------------------------------------------------------------
    # 11. Register this version as latest
    # ------------------------------------------------------------------
    set_latest(
        ENGINE_NAME,
        version,
    )

    logger.info(
        "Saved version %s and set it as latest.",
        version,
    )

    return version


if __name__ == "__main__":
    train()