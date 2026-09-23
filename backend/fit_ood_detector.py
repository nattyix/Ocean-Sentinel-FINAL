"""
Fit the persistent CV OOD detector.

Uses ONLY the in-domain validation features to fit:
- class-conditional feature means
- class-conditional feature variances
- validation-derived OOD thresholds

The test set and external OOD set are NOT used for fitting.
"""

from pathlib import Path
import json

import numpy as np

from app.services.inference.model_loader import load_cv_bundle


# ---------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent

OOD_DIR = (
    BACKEND_DIR
    / "models"
    / "artifacts"
    / "cv"
    / "ood"
)

VAL_FEATURES_PATH = OOD_DIR / "in_domain_val_features.npy"

DATASET_ROOT = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
)

VAL_DIR = DATASET_ROOT / "2. Validation"

STATS_PATH = OOD_DIR / "ood_detector_stats.npz"
METADATA_PATH = OOD_DIR / "ood_detector.json"


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

CLASS_NAMES = [
    "beaufort_1",
    "beaufort_2",
    "beaufort_3",
    "beaufort_4",
]

VARIANCE_EPSILON = 1e-6

# Operational thresholds derived ONLY from validation scores.
#
# score < p96       -> KNOWN
# p96 <= score < p98 -> UNCERTAIN
# score >= p98      -> UNKNOWN
KNOWN_PERCENTILE = 96.0
UNKNOWN_PERCENTILE = 98.0


def load_validation_labels() -> np.ndarray:
    """
    Reconstruct validation labels in the same ordering used during
    feature extraction.

    MU-SSiD validation folders:
        1 -> beaufort_1
        2 -> beaufort_2
        3 -> beaufort_3
        4 -> beaufort_4
    """

    labels = []

    valid_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".bmp",
        ".tif",
        ".tiff",
        ".webp",
    }

    for class_index in range(4):
        folder = VAL_DIR / str(class_index + 1)

        if not folder.exists():
            raise FileNotFoundError(
                f"Validation class folder not found: {folder}"
            )

        files = sorted(
            p
            for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in valid_extensions
        )

        print(
            f"{CLASS_NAMES[class_index]}: "
            f"{len(files)} validation images"
        )

        labels.extend([class_index] * len(files))

    return np.asarray(labels, dtype=np.int64)


def calculate_scores(
    features: np.ndarray,
    class_means: np.ndarray,
    class_variances: np.ndarray,
):
    """
    Calculate class-conditional standardized feature distance.

    For every image:
    1. Compare feature vector against every class.
    2. Standardize each feature dimension using that class variance.
    3. Compute RMS standardized distance.
    4. Use the minimum class distance as the OOD score.
    """

    all_distances = []

    for class_index in range(len(CLASS_NAMES)):
        diff = features - class_means[class_index]

        standardized_squared = (
            diff * diff
        ) / class_variances[class_index]

        distance = np.sqrt(
            np.mean(standardized_squared, axis=1)
        )

        all_distances.append(distance)

    all_distances = np.stack(all_distances, axis=1)

    nearest_classes = np.argmin(all_distances, axis=1)
    scores = np.min(all_distances, axis=1)

    return scores, nearest_classes


def main():
    print("=" * 70)
    print("FITTING CLASS-CONDITIONAL CV OOD DETECTOR")
    print("=" * 70)

    if not VAL_FEATURES_PATH.exists():
        raise FileNotFoundError(
            f"Validation feature file not found:\n"
            f"{VAL_FEATURES_PATH}"
        )

    print("\nLoading validation features...")

    features = np.load(VAL_FEATURES_PATH)

    print(f"Validation features: {features.shape}")

    if features.ndim != 2:
        raise ValueError(
            f"Expected a 2D feature matrix, got {features.shape}"
        )

    if features.shape[1] != 1280:
        raise ValueError(
            f"Expected 1280-dimensional MobileNetV2 features, "
            f"got {features.shape[1]}"
        )

    print("\nLoading validation labels...")

    labels = load_validation_labels()

    print(f"Validation labels:   {labels.shape}")

    if len(labels) != len(features):
        raise ValueError(
            "Feature/label count mismatch: "
            f"{len(features)} features vs {len(labels)} labels"
        )

    # --------------------------------------------------------------
    # Fit class statistics
    # --------------------------------------------------------------

    print("\nFitting class statistics...")

    class_means = []
    class_variances = []

    for class_index, class_name in enumerate(CLASS_NAMES):
        class_features = features[labels == class_index]

        if len(class_features) == 0:
            raise ValueError(
                f"No validation features found for {class_name}"
            )

        mean = class_features.mean(axis=0)

        variance = class_features.var(axis=0)
        variance = np.maximum(
            variance,
            VARIANCE_EPSILON,
        )

        class_means.append(mean)
        class_variances.append(variance)

        print(
            f"{class_name}: "
            f"{len(class_features)} samples"
        )

    class_means = np.stack(class_means).astype(np.float32)
    class_variances = np.stack(class_variances).astype(np.float32)

    print("\nClass means shape:     ", class_means.shape)
    print("Class variances shape: ", class_variances.shape)

    # --------------------------------------------------------------
    # Calculate validation OOD scores
    # --------------------------------------------------------------

    print("\nCalculating validation OOD scores...")

    scores, nearest_classes = calculate_scores(
        features,
        class_means,
        class_variances,
    )

    p95 = float(np.percentile(scores, 95))
    p96 = float(np.percentile(scores, 96))
    p98 = float(np.percentile(scores, 98))
    p99 = float(np.percentile(scores, 99))

    known_threshold = p96
    unknown_threshold = p98

    nearest_accuracy = float(
        np.mean(nearest_classes == labels)
    )

    print("\nValidation score statistics")
    print("-" * 70)

    print(f"Mean:   {scores.mean():.4f}")
    print(f"Median: {np.median(scores):.4f}")
    print(f"P95:    {p95:.4f}")
    print(f"P96:    {p96:.4f}")
    print(f"P98:    {p98:.4f}")
    print(f"P99:    {p99:.4f}")

    print(
        f"\nNearest-class agreement: "
        f"{nearest_accuracy * 100:.2f}%"
    )

    print("\nOperational thresholds")
    print("-" * 70)

    print(
        f"KNOWN:     score < {known_threshold:.4f}"
    )
    print(
        f"UNCERTAIN: {known_threshold:.4f} "
        f"<= score < {unknown_threshold:.4f}"
    )
    print(
        f"UNKNOWN:   score >= {unknown_threshold:.4f}"
    )

    # --------------------------------------------------------------
    # Tie detector to current CV model
    # --------------------------------------------------------------

    print("\nLoading current CV model metadata...")

    bundle = load_cv_bundle()
    model_version = bundle.metadata.version

    print(f"Model version: {model_version}")

    # --------------------------------------------------------------
    # Save numerical detector statistics
    # --------------------------------------------------------------

    OOD_DIR.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        STATS_PATH,
        class_means=class_means,
        class_variances=class_variances,
    )

    # --------------------------------------------------------------
    # Save detector metadata
    # --------------------------------------------------------------

    metadata = {
        "engine": "cv",
        "method": "class_conditional_standardized_distance",
        "model_version": model_version,
        "feature_dimension": int(features.shape[1]),
        "validation_images": int(len(features)),
        "classes": CLASS_NAMES,
        "variance_epsilon": VARIANCE_EPSILON,
        "statistics_file": STATS_PATH.name,
        "thresholds": {
            "known_max": known_threshold,
            "unknown_min": unknown_threshold,
            "known_percentile": KNOWN_PERCENTILE,
            "unknown_percentile": UNKNOWN_PERCENTILE,
        },
        "validation_score_statistics": {
            "mean": float(scores.mean()),
            "median": float(np.median(scores)),
            "p95": p95,
            "p96": p96,
            "p98": p98,
            "p99": p99,
            "nearest_class_agreement": nearest_accuracy,
        },
    }

    with open(
        METADATA_PATH,
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(
            metadata,
            f,
            indent=2,
        )

    print("\n" + "=" * 70)
    print("OOD DETECTOR SAVED SUCCESSFULLY")
    print("=" * 70)

    print(f"\nStatistics:\n{STATS_PATH}")
    print(f"\nMetadata:\n{METADATA_PATH}")

    print(
        "\nThe detector was fitted using validation data only."
    )


if __name__ == "__main__":
    main()