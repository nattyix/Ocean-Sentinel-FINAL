from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
OOD_DIR = ROOT / "models/artifacts/cv/ood"


print("=" * 70)
print("OOD THRESHOLD OPERATING-POINT ANALYSIS")
print("=" * 70)


# ---------------------------------------------------------------------
# Load feature matrices
# ---------------------------------------------------------------------

val_features = np.load(
    OOD_DIR / "in_domain_val_features.npy"
)

test_features = np.load(
    OOD_DIR / "in_domain_test_features.npy"
)

ood_features = np.load(
    OOD_DIR / "ood_features.npy"
)


# ---------------------------------------------------------------------
# Recover labels
# ---------------------------------------------------------------------

VAL_DIR = ROOT / "../datasets/raw/images/224x224/224x224/2. Validation"
TEST_DIR = ROOT / "../datasets/raw/images/224x224/224x224/3. Testing"

CLASS_NAMES = [
    "beaufort_1",
    "beaufort_2",
    "beaufort_3",
    "beaufort_4",
]


def get_image_paths(directory):
    extensions = {".jpg", ".jpeg", ".JPG", ".JPEG", ".png", ".PNG"}

    return sorted(
        [
            path
            for path in directory.rglob("*")
            if path.is_file() and path.suffix in extensions
        ]
    )


def get_labels(directory):
    paths = get_image_paths(directory)

    mapping = {
        "1": 0,
        "2": 1,
        "3": 2,
        "4": 3,
    }

    return np.asarray(
        [mapping[path.parent.name] for path in paths],
        dtype=np.int64,
    )


val_labels = get_labels(VAL_DIR)
test_labels = get_labels(TEST_DIR)


# ---------------------------------------------------------------------
# Method 1: class-conditional standardized distance
# ---------------------------------------------------------------------

print()
print("Calculating class-conditional distance...")

class_means = []
class_vars = []

for class_index in range(4):

    features = val_features[
        val_labels == class_index
    ]

    class_means.append(
        features.mean(axis=0)
    )

    class_vars.append(
        np.maximum(
            features.var(axis=0),
            1e-6,
        )
    )

class_means = np.asarray(
    class_means,
    dtype=np.float32,
)

class_vars = np.asarray(
    class_vars,
    dtype=np.float32,
)


def class_distance(features):

    distances = []

    for class_index in range(4):

        difference = (
            features -
            class_means[class_index]
        )

        distance = np.sqrt(
            np.mean(
                (
                    difference * difference
                )
                /
                class_vars[class_index],
                axis=1,
            )
        )

        distances.append(distance)

    return np.min(
        np.stack(distances, axis=1),
        axis=1,
    )


class_val = class_distance(val_features)
class_test = class_distance(test_features)
class_ood = class_distance(ood_features)


# ---------------------------------------------------------------------
# Method 2: regularized Mahalanobis
# ---------------------------------------------------------------------

print("Calculating regularized Mahalanobis distance...")

from sklearn.covariance import LedoitWolf


mahalanobis_models = []

for class_index in range(4):

    features = val_features[
        val_labels == class_index
    ]

    model = LedoitWolf()
    model.fit(features)

    mahalanobis_models.append(
        {
            "mean": features.mean(axis=0),
            "model": model,
        }
    )


def mahalanobis_distance(features):

    distances = []

    for class_model in mahalanobis_models:

        centered = (
            features -
            class_model["mean"]
        )

        distance = class_model[
            "model"
        ].mahalanobis(centered)

        distance = np.sqrt(
            np.maximum(distance, 0)
        )

        distances.append(distance)

    return np.min(
        np.stack(distances, axis=1),
        axis=1,
    )


mah_val = mahalanobis_distance(
    val_features
)

mah_test = mahalanobis_distance(
    test_features
)

mah_ood = mahalanobis_distance(
    ood_features
)


# ---------------------------------------------------------------------
# Analyze percentile thresholds
#
# The threshold is always derived from validation data.
# ---------------------------------------------------------------------

percentiles = [
    90,
    92,
    94,
    95,
    96,
    97,
    98,
    99,
    99.5,
]


def print_analysis(
    name,
    val_scores,
    test_scores,
    ood_scores,
):

    print()
    print("=" * 70)
    print(name)
    print("=" * 70)

    print()
    print(
        f"{'Percentile':<12}"
        f"{'Threshold':<14}"
        f"{'Test FPR':<14}"
        f"{'OOD Detection':<16}"
        f"{'Overall Accuracy':<16}"
    )

    print("-" * 70)

    for percentile in percentiles:

        threshold = np.percentile(
            val_scores,
            percentile,
        )

        test_flagged = (
            test_scores >= threshold
        )

        ood_flagged = (
            ood_scores >= threshold
        )

        test_fpr = np.mean(
            test_flagged
        )

        ood_detection = np.mean(
            ood_flagged
        )

        total_correct = (
            np.sum(~test_flagged)
            +
            np.sum(ood_flagged)
        )

        total = (
            len(test_scores)
            +
            len(ood_scores)
        )

        overall_accuracy = (
            total_correct / total
        )

        print(
            f"{percentile:<12.1f}"
            f"{threshold:<14.4f}"
            f"{test_fpr * 100:<14.2f}"
            f"{ood_detection * 100:<16.2f}"
            f"{overall_accuracy * 100:<16.2f}"
        )


# ---------------------------------------------------------------------
# Print both methods
# ---------------------------------------------------------------------

print_analysis(
    "CLASS-CONDITIONAL DISTANCE",
    class_val,
    class_test,
    class_ood,
)

print_analysis(
    "REGULARIZED MAHALANOBIS",
    mah_val,
    mah_test,
    mah_ood,
)


# ---------------------------------------------------------------------
# Suggested practical operating points
#
# These are NOT claimed as universal optimal thresholds.
# They simply highlight useful tradeoffs for this evaluation.
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("PRACTICAL OPERATING-POINT SUMMARY")
print("=" * 70)


def summarize(
    name,
    val_scores,
    test_scores,
    ood_scores,
):

    print()
    print(name)
    print("-" * 70)

    for target_fpr in [
        0.01,
        0.02,
        0.05,
        0.10,
    ]:

        threshold = np.percentile(
            val_scores,
            (1 - target_fpr) * 100,
        )

        test_fpr = np.mean(
            test_scores >= threshold
        )

        ood_detection = np.mean(
            ood_scores >= threshold
        )

        print(
            f"Validation tail {target_fpr * 100:.0f}%: "
            f"threshold={threshold:.4f}, "
            f"test FPR={test_fpr * 100:.2f}%, "
            f"OOD detection={ood_detection * 100:.2f}%"
        )


summarize(
    "Class-conditional distance",
    class_val,
    class_test,
    class_ood,
)

summarize(
    "Regularized Mahalanobis",
    mah_val,
    mah_test,
    mah_ood,
)


print()
print("=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)