from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import f1_score, roc_auc_score

from ml.geomagnetic.dataset import (
    FEATURE_COLUMNS,
    label_kp_storm,
    load_geomagnetic_dataset,
)
from ml.geomagnetic.model import (
    isolation_forest_anomaly_score,
    one_class_svm_anomaly_score,
)


VERSION = "20260914-050403"

IF_THRESHOLD = 0.05693872528971988
SVM_THRESHOLD = 461.0943414069924


def main() -> None:
    print("Loading dataset...")

    df = load_geomagnetic_dataset().frame

    n = len(df)

    train_end = int(n * 0.70)
    validation_end = int(n * 0.85)

    validation_df = df.iloc[train_end:validation_end].copy()

    print()
    print("=== MULTI-WINDOW VALIDATION ===")
    print(f"Total validation rows: {len(validation_df)}")
    print(
        "Total validation storms:",
        int((label_kp_storm(validation_df) > 0).sum()),
    )

    artifact_dir = (
        Path("..")
        / "models"
        / "artifacts"
        / "geomagnetic"
        / VERSION
    )

    scaler = joblib.load(
        artifact_dir / "scaler.pkl"
    )

    isolation_forest = joblib.load(
        artifact_dir / "isolation_forest.pkl"
    )

    one_class_svm = joblib.load(
        artifact_dir / "one_class_svm.pkl"
    )

    X = scaler.transform(
        validation_df[FEATURE_COLUMNS].to_numpy()
    )

    y = (
        label_kp_storm(validation_df) > 0
    ).astype(int)

    indices = np.array_split(
        np.arange(len(validation_df)),
        3,
    )

    iso_f1_scores = []
    svm_f1_scores = []

    iso_auc_scores = []
    svm_auc_scores = []

    for window_number, window_indices in enumerate(
        indices,
        start=1,
    ):
        X_window = X[window_indices]
        y_window = y[window_indices]

        iso_scores = isolation_forest_anomaly_score(
            isolation_forest,
            X_window,
        )

        svm_scores = one_class_svm_anomaly_score(
            one_class_svm,
            X_window,
        )

        iso_predictions = (
            iso_scores >= IF_THRESHOLD
        ).astype(int)

        svm_predictions = (
            svm_scores >= SVM_THRESHOLD
        ).astype(int)

        iso_f1 = f1_score(
            y_window,
            iso_predictions,
            zero_division=0,
        )

        svm_f1 = f1_score(
            y_window,
            svm_predictions,
            zero_division=0,
        )

        iso_auc = roc_auc_score(
            y_window,
            iso_scores,
        )

        svm_auc = roc_auc_score(
            y_window,
            svm_scores,
        )

        iso_f1_scores.append(iso_f1)
        svm_f1_scores.append(svm_f1)

        iso_auc_scores.append(iso_auc)
        svm_auc_scores.append(svm_auc)

        print()
        print(f"--- Window {window_number} ---")
        print(
            "Rows:",
            len(window_indices),
            "| Storms:",
            int(y_window.sum()),
        )

        print(
            "Isolation Forest | "
            f"F1: {iso_f1:.4f} | "
            f"ROC-AUC: {iso_auc:.4f} | "
            f"Predicted anomalies: "
            f"{int(iso_predictions.sum())}"
        )

        print(
            "One-Class SVM    | "
            f"F1: {svm_f1:.4f} | "
            f"ROC-AUC: {svm_auc:.4f} | "
            f"Predicted anomalies: "
            f"{int(svm_predictions.sum())}"
        )

    print()
    print("=== AGGREGATE VALIDATION ===")

    print(
        "Isolation Forest mean F1:",
        f"{np.mean(iso_f1_scores):.4f}",
    )

    print(
        "Isolation Forest mean ROC-AUC:",
        f"{np.mean(iso_auc_scores):.4f}",
    )

    print(
        "One-Class SVM mean F1:",
        f"{np.mean(svm_f1_scores):.4f}",
    )

    print(
        "One-Class SVM mean ROC-AUC:",
        f"{np.mean(svm_auc_scores):.4f}",
    )


if __name__ == "__main__":
    main()