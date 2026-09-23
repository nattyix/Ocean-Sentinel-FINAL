from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import (
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

from ml.shared import registry
from ml.wave.dataset import (
    chronological_split,
    label_statistical_extremes,
    load_wave_dataset,
)
from ml.wave.model import (
    isolation_forest_anomaly_score,
    make_sequences,
    train_isolation_forest,
    train_lstm_autoencoder,
    lstm_reconstruction_error,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


ROOT = Path(__file__).resolve().parents[3]

RAW_DIR = ROOT / "datasets" / "raw" / "wave"


FEATURE_NAMES = [
    "wave_height_m",
    "dominant_wave_period_s",
    "wind_speed_mps",
    "atmospheric_pressure_hpa",
    "wave_height_rolling_mean_m",
    "wave_height_rolling_std_m",
    "wave_energy",
    "pressure_trend_hpa_per_hr",
    "wind_trend_mps_per_hr",
]


SEQUENCE_WINDOW = 12

ANOMALY_PERCENTILE = 95

LSTM_HIDDEN_SIZE = 32

ISOLATION_FOREST_CONTAMINATION = 0.05

RANDOM_SEED = 42


def evaluate_scores(
    scores: np.ndarray,
    labels: np.ndarray,
    threshold: float,
) -> dict:

    predictions = (scores >= threshold).astype(int)

    precision = precision_score(
        labels,
        predictions,
        zero_division=0,
    )

    recall = recall_score(
        labels,
        predictions,
        zero_division=0,
    )

    f1 = f1_score(
        labels,
        predictions,
        zero_division=0,
    )

    try:
        roc_auc = roc_auc_score(
            labels,
            scores,
        )
    except ValueError:
        roc_auc = float("nan")

    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "roc_auc": float(roc_auc),
    }


def train(raw_dir: Path | None = None) -> None:
    """Train the Wave models.

    Args:
        raw_dir: Optional directory containing the Wave dataset.
            If omitted, the production Wave dataset directory is used.
    """

    if raw_dir is None:
        raw_dir = RAW_DIR
    else:
        raw_dir = Path(raw_dir)

    np.random.seed(RANDOM_SEED)

    logger.info(
        "Loading NDBC historical data from %s",
        raw_dir,
    )

    dataset = load_wave_dataset(raw_dir)

    df = dataset.frame.copy()

    logger.info(
        "Loaded %d rows from %s",
        len(df),
        dataset.source_files,
    )

    # label_statistical_extremes returns a NumPy array
    # containing the anomaly labels.
    df["is_anomaly"] = label_statistical_extremes(df)

    train_df, val_df, test_df = chronological_split(df)

    logger.info(
        "Split: train=%d val=%d test=%d",
        len(train_df),
        len(val_df),
        len(test_df),
    )

    y_train = train_df["is_anomaly"].to_numpy(
        dtype=int
    )

    y_val = val_df["is_anomaly"].to_numpy(
        dtype=int
    )

    y_test = test_df["is_anomaly"].to_numpy(
        dtype=int
    )

    X_train_raw = train_df[
        FEATURE_NAMES
    ].to_numpy(dtype=float)

    X_val_raw = val_df[
        FEATURE_NAMES
    ].to_numpy(dtype=float)

    X_test_raw = test_df[
        FEATURE_NAMES
    ].to_numpy(dtype=float)

    scaler = StandardScaler()

    X_train = scaler.fit_transform(
        X_train_raw
    )

    X_val = scaler.transform(
        X_val_raw
    )

    X_test = scaler.transform(
        X_test_raw
    )

    # =========================================================
    # ISOLATION FOREST
    # =========================================================

    logger.info(
        "Training Isolation Forest..."
    )

    isolation_forest = train_isolation_forest(
        X_train,
        contamination=ISOLATION_FOREST_CONTAMINATION,
        seed=RANDOM_SEED,
    )

    iso_train_scores = (
        isolation_forest_anomaly_score(
            isolation_forest,
            X_train,
        )
    )

    iso_val_scores = (
        isolation_forest_anomaly_score(
            isolation_forest,
            X_val,
        )
    )

    iso_test_scores = (
        isolation_forest_anomaly_score(
            isolation_forest,
            X_test,
        )
    )

    # IMPORTANT:
    # Threshold is determined ONLY from validation data.
    iso_threshold = float(
        np.percentile(
            iso_val_scores,
            ANOMALY_PERCENTILE,
        )
    )

    iso_val_metrics = evaluate_scores(
        iso_val_scores,
        y_val,
        iso_threshold,
    )

    iso_test_metrics = evaluate_scores(
        iso_test_scores,
        y_test,
        iso_threshold,
    )

    # =========================================================
    # LSTM AUTOENCODER
    # =========================================================

    logger.info(
        "Training LSTM-Autoencoder..."
    )

    # The existing model.py expects:
    # train_lstm_autoencoder(
    #     train_sequences,
    #     n_features,
    #     epochs,
    #     hidden_size,
    #     lr,
    #     seed
    # )

    train_sequences = make_sequences(
        X_train,
        SEQUENCE_WINDOW,
    )

    lstm_autoencoder, lstm_training_losses = (
        train_lstm_autoencoder(
            train_sequences,
            n_features=X_train.shape[1],
            epochs=30,
            hidden_size=LSTM_HIDDEN_SIZE,
            lr=1e-3,
            seed=RANDOM_SEED,
        )
    )

    val_sequences = make_sequences(
        X_val,
        SEQUENCE_WINDOW,
    )

    test_sequences = make_sequences(
        X_test,
        SEQUENCE_WINDOW,
    )

    lstm_train_scores = (
        lstm_reconstruction_error(
            lstm_autoencoder,
            train_sequences,
        )
    )

    lstm_val_scores = (
        lstm_reconstruction_error(
            lstm_autoencoder,
            val_sequences,
        )
    )

    lstm_test_scores = (
        lstm_reconstruction_error(
            lstm_autoencoder,
            test_sequences,
        )
    )

    lstm_val_labels = y_val[
        SEQUENCE_WINDOW - 1:
    ]

    lstm_test_labels = y_test[
        SEQUENCE_WINDOW - 1:
    ]

    # Threshold is determined ONLY from validation data.
    lstm_threshold = float(
        np.percentile(
            lstm_val_scores,
            ANOMALY_PERCENTILE,
        )
    )

    lstm_val_metrics = evaluate_scores(
        lstm_val_scores,
        lstm_val_labels,
        lstm_threshold,
    )

    lstm_test_metrics = evaluate_scores(
        lstm_test_scores,
        lstm_test_labels,
        lstm_threshold,
    )

    # =========================================================
    # MODEL COMPARISON
    # =========================================================

    comparison = {
        "isolation_forest": {
            "validation": iso_val_metrics,
            "test": iso_test_metrics,
        },
        "lstm_autoencoder": {
            "validation": lstm_val_metrics,
            "test": lstm_test_metrics,
        },
    }

    logger.info(
        "Comparison: %s",
        comparison,
    )

    # =========================================================
    # DEPLOYMENT DECISION
    # =========================================================

    # The current Wave API accepts a single observation.
    # LSTM requires a sequence of 12 observations.
    #
    # Therefore Isolation Forest is the deployable model.
    # LSTM is retained as a training-time comparison model.

    best_name = "isolation_forest"

    logger.info(
        "Selected deployable model: %s",
        best_name,
    )

    deployment_reason = (
        "Isolation Forest is selected for deployment "
        "because the current Wave inference API accepts "
        "a single observation, while the LSTM autoencoder "
        "requires a historical sequence of 12 observations. "
        "The LSTM is retained as a training-time comparison "
        "model."
    )

    # =========================================================
    # CREATE ARTIFACT VERSION
    # =========================================================

    version = datetime.utcnow().strftime(
        "%Y%m%d-%H%M%S"
    )

    artifact_dir = registry.version_dir("wave", version)

    artifact_dir.mkdir(
        parents=True,
        exist_ok=False,
    )

    # =========================================================
    # SAVE MODELS
    # =========================================================

    joblib.dump(
        isolation_forest,
        artifact_dir / "isolation_forest.pkl",
    )

    joblib.dump(
        scaler,
        artifact_dir / "scaler.pkl",
    )

    # Save LSTM comparison model.
    import torch

    torch.save(
        lstm_autoencoder.state_dict(),
        artifact_dir / "lstm_autoencoder.pt",
    )

    # =========================================================
    # METADATA
    # =========================================================

    metadata = {
        "engine": "wave",
        "version": version,
        "framework": "sklearn",
        "model_class": "isolation_forest",
        "trained_at": version,
        "feature_names": FEATURE_NAMES,
        "hyperparameters": {
            "sequence_window": SEQUENCE_WINDOW,
            "anomaly_percentile": ANOMALY_PERCENTILE,
            "lstm_hidden_size": LSTM_HIDDEN_SIZE,
            "isolation_forest_contamination": (
                ISOLATION_FOREST_CONTAMINATION
            ),
        },
        "random_seed": RANDOM_SEED,
        "dataset_summary": {
            "row_count": len(df),
            "source_files": dataset.source_files,
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
        },
        "is_preliminary": False,
        "preliminary_note": "",
        "extra": {
            "selected_model": best_name,
            "anomaly_threshold": iso_threshold,
            "threshold_source": "validation_only",
            "threshold_percentile": ANOMALY_PERCENTILE,
            "isolation_forest_threshold": iso_threshold,
            "lstm_autoencoder_threshold": lstm_threshold,
            "deployment_reason": deployment_reason,
        },
    }

    with open(
        artifact_dir / "metadata.json",
        "w",
        encoding="utf-8",
    ) as f:

        json.dump(
            metadata,
            f,
            indent=2,
        )

    # =========================================================
    # TRAINING REPORT
    # =========================================================

    report = {
        "engine": "wave",
        "version": version,
        "dataset": {
            "row_count": len(df),
            "source_files": dataset.source_files,
            "train_rows": len(train_df),
            "validation_rows": len(val_df),
            "test_rows": len(test_df),
            "train_anomaly_count": int(
                y_train.sum()
            ),
            "validation_anomaly_count": int(
                y_val.sum()
            ),
            "test_anomaly_count": int(
                y_test.sum()
            ),
        },
        "thresholding": {
            "method": "validation percentile",
            "percentile": ANOMALY_PERCENTILE,
            "isolation_forest_threshold": iso_threshold,
            "lstm_autoencoder_threshold": lstm_threshold,
        },
        "model_comparison": comparison,
        "selected_deployable_model": best_name,
        "deployment_reason": deployment_reason,
        "lstm_training": {
            "epochs": 30,
            "final_training_loss": (
                float(lstm_training_losses[-1])
                if lstm_training_losses
                else None
            ),
        },
    }

    with open(
        artifact_dir / "training_report.json",
        "w",
        encoding="utf-8",
    ) as f:

        json.dump(
            report,
            f,
            indent=2,
        )

    # =========================================================
    # REGISTER AS LATEST
    # =========================================================

    registry.set_latest(
        "wave",
        version,
    )

    logger.info(
        "Saved version %s, set as latest.",
        version,
    )
    return version


if __name__ == "__main__":
    train()