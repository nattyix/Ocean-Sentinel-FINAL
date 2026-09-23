from pathlib import Path

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.metrics import roc_auc_score, roc_curve


ROOT = Path(__file__).resolve().parent

VAL_DIR = ROOT / "../datasets/raw/images/224x224/224x224/2. Validation"
TEST_DIR = ROOT / "../datasets/raw/images/224x224/224x224/3. Testing"

OOD_DIR = ROOT / "models/artifacts/cv/ood"

VAL_FILE = OOD_DIR / "in_domain_val_features.npy"
TEST_FILE = OOD_DIR / "in_domain_test_features.npy"
OOD_FILE = OOD_DIR / "ood_features.npy"


CLASS_NAMES = [
    "beaufort_1",
    "beaufort_2",
    "beaufort_3",
    "beaufort_4",
]


print("=" * 70)
print("REGULARIZED MAHALANOBIS OOD EVALUATION")
print("=" * 70)


# ---------------------------------------------------------------------
# Load features
# ---------------------------------------------------------------------

val_features = np.load(VAL_FILE)
test_features = np.load(TEST_FILE)
ood_features = np.load(OOD_FILE)

print()
print("Validation features:", val_features.shape)
print("Test features:      ", test_features.shape)
print("OOD features:       ", ood_features.shape)


# ---------------------------------------------------------------------
# Recover class labels from the dataset folders.
#
# Folder structure:
#
#   1 -> beaufort_1
#   2 -> beaufort_2
#   3 -> beaufort_3
#   4 -> beaufort_4
# ---------------------------------------------------------------------

def get_image_paths(directory):
    extensions = {".jpg", ".jpeg", ".JPG", ".JPEG", ".png", ".PNG"}

    paths = [
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix in extensions
    ]

    return sorted(paths)


def get_labels(directory):
    paths = get_image_paths(directory)

    class_mapping = {
        "1": 0,
        "2": 1,
        "3": 2,
        "4": 3,
    }

    labels = []

    for path in paths:
        parent_name = path.parent.name

        if parent_name not in class_mapping:
            raise ValueError(
                f"Unexpected class folder '{parent_name}' for image {path}"
            )

        labels.append(class_mapping[parent_name])

    return np.asarray(labels, dtype=np.int64)


val_labels = get_labels(VAL_DIR)
test_labels = get_labels(TEST_DIR)

print()
print("Validation labels:", val_labels.shape)
print("Test labels:      ", test_labels.shape)


if len(val_labels) != len(val_features):
    raise ValueError("Validation labels/features length mismatch.")

if len(test_labels) != len(test_features):
    raise ValueError("Test labels/features length mismatch.")


# ---------------------------------------------------------------------
# Fit class-conditional regularized covariance models.
#
# Ledoit-Wolf shrinkage gives us a stable covariance estimate without
# trying to invert a raw 1280 x 1280 covariance matrix.
#
# IMPORTANT:
# All statistics are learned ONLY from validation data.
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("FITTING REGULARIZED CLASS DISTRIBUTIONS")
print("=" * 70)

class_models = []

for class_index, class_name in enumerate(CLASS_NAMES):

    class_features = val_features[
        val_labels == class_index
    ]

    print()
    print(
        f"Fitting {class_name}: "
        f"{len(class_features)} validation images"
    )

    mean = class_features.mean(axis=0)

    print("  Estimating covariance with Ledoit-Wolf shrinkage...")

    covariance_model = LedoitWolf(
        assume_centered=False
    )

    covariance_model.fit(class_features)

    class_models.append(
        {
            "mean": mean,
            "covariance": covariance_model,
        }
    )

    print(
        f"  Shrinkage coefficient: "
        f"{covariance_model.shrinkage_:.6f}"
    )


# ---------------------------------------------------------------------
# Calculate Mahalanobis distance to each class.
#
# For each image we calculate:
#
#   distance(image, beaufort_1)
#   distance(image, beaufort_2)
#   distance(image, beaufort_3)
#   distance(image, beaufort_4)
#
# The minimum distance is used as the OOD score.
#
# HIGHER SCORE = MORE OOD-LIKE
# ---------------------------------------------------------------------

def class_conditional_mahalanobis(features):

    distances = []

    for model_info in class_models:

        mean = model_info["mean"]
        covariance_model = model_info["covariance"]

        centered = features - mean

        distance = covariance_model.mahalanobis(
            centered
        )

        distance = np.sqrt(
            np.maximum(distance, 0.0)
        )

        distances.append(distance)

    distances = np.stack(
        distances,
        axis=1
    )

    minimum_distance = distances.min(
        axis=1
    )

    nearest_class = distances.argmin(
        axis=1
    )

    return (
        minimum_distance,
        nearest_class,
        distances,
    )


print()
print("=" * 70)
print("CALCULATING MAHALANOBIS DISTANCES")
print("=" * 70)

print()
print("Validation...")

val_scores, val_nearest_class, _ = (
    class_conditional_mahalanobis(
        val_features
    )
)

print("Test...")

test_scores, test_nearest_class, _ = (
    class_conditional_mahalanobis(
        test_features
    )
)

print("OOD...")

ood_scores, ood_nearest_class, _ = (
    class_conditional_mahalanobis(
        ood_features
    )
)


# ---------------------------------------------------------------------
# Build final ID vs OOD evaluation set.
#
# 0 = known MU-SSiD test image
# 1 = external Places365 image
#
# Test remains completely untouched during fitting.
# ---------------------------------------------------------------------

y_true = np.concatenate(
    [
        np.zeros(
            len(test_scores),
            dtype=np.int32,
        ),
        np.ones(
            len(ood_scores),
            dtype=np.int32,
        ),
    ]
)

y_scores = np.concatenate(
    [
        test_scores,
        ood_scores,
    ]
)


# ---------------------------------------------------------------------
# AUROC
# ---------------------------------------------------------------------

auroc = roc_auc_score(
    y_true,
    y_scores,
)


# ---------------------------------------------------------------------
# FPR95
#
# False positive rate when the OOD true-positive rate reaches 95%.
# ---------------------------------------------------------------------

fpr, tpr, thresholds = roc_curve(
    y_true,
    y_scores,
)

valid_indices = np.where(
    tpr >= 0.95
)[0]

if len(valid_indices) > 0:

    index = valid_indices[0]

    fpr95 = fpr[index]

    fpr95_threshold = thresholds[index]

else:

    fpr95 = 1.0

    fpr95_threshold = float("inf")


# ---------------------------------------------------------------------
# Validation-derived thresholds
#
# These are NOT optimized using the test or OOD samples.
# ---------------------------------------------------------------------

threshold_95 = np.percentile(
    val_scores,
    95,
)

threshold_99 = np.percentile(
    val_scores,
    99,
)


def evaluate_threshold(threshold):

    test_ood = (
        test_scores >= threshold
    )

    external_ood = (
        ood_scores >= threshold
    )

    test_false_positive_rate = (
        np.mean(test_ood)
    )

    ood_detection_rate = (
        np.mean(external_ood)
    )

    return (
        test_false_positive_rate,
        ood_detection_rate,
    )


test_fpr_95, ood_tpr_95 = (
    evaluate_threshold(
        threshold_95
    )
)

test_fpr_99, ood_tpr_99 = (
    evaluate_threshold(
        threshold_99
    )
)


# ---------------------------------------------------------------------
# Nearest-class agreement
# ---------------------------------------------------------------------

nearest_class_accuracy = np.mean(
    test_nearest_class == test_labels
)


# ---------------------------------------------------------------------
# Print results
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("RESULTS")
print("=" * 70)

print()
print("Distance statistics")
print("-" * 70)

print(
    f"Validation mean:   "
    f"{val_scores.mean():.4f}"
)

print(
    f"Validation median: "
    f"{np.median(val_scores):.4f}"
)

print(
    f"Validation 95th:   "
    f"{threshold_95:.4f}"
)

print(
    f"Validation 99th:   "
    f"{threshold_99:.4f}"
)

print()
print(
    f"Test mean distance: "
    f"{test_scores.mean():.4f}"
)

print(
    f"OOD mean distance:  "
    f"{ood_scores.mean():.4f}"
)

print()
print(
    "Nearest-class agreement on MU-SSiD test:"
)

print(
    f"{nearest_class_accuracy:.4f} "
    f"({nearest_class_accuracy * 100:.2f}%)"
)


print()
print("=" * 70)
print("OOD DETECTION PERFORMANCE")
print("=" * 70)

print()
print(
    f"AUROC: "
    f"{auroc:.4f} "
    f"({auroc * 100:.2f}%)"
)

print(
    f"FPR95: "
    f"{fpr95:.4f} "
    f"({fpr95 * 100:.2f}%)"
)


print()
print(
    "Validation-derived threshold: "
    "95th percentile"
)

print("-" * 70)

print(
    f"Threshold: "
    f"{threshold_95:.4f}"
)

print(
    f"MU-SSiD test false OOD rate: "
    f"{test_fpr_95:.4f} "
    f"({test_fpr_95 * 100:.2f}%)"
)

print(
    f"Places365 detection rate: "
    f"{ood_tpr_95:.4f} "
    f"({ood_tpr_95 * 100:.2f}%)"
)


print()
print(
    "Validation-derived threshold: "
    "99th percentile"
)

print("-" * 70)

print(
    f"Threshold: "
    f"{threshold_99:.4f}"
)

print(
    f"MU-SSiD test false OOD rate: "
    f"{test_fpr_99:.4f} "
    f"({test_fpr_99 * 100:.2f}%)"
)

print(
    f"Places365 detection rate: "
    f"{ood_tpr_99:.4f} "
    f"({ood_tpr_99 * 100:.2f}%)"
)


# ---------------------------------------------------------------------
# Save results
# ---------------------------------------------------------------------

results_file = (
    OOD_DIR /
    "mahalanobis_ood_results.txt"
)

with results_file.open(
    "w",
    encoding="utf-8",
) as file:

    file.write(
        "Ocean Sentinel - Regularized Mahalanobis OOD Evaluation\n"
    )

    file.write(
        "=" * 60 + "\n\n"
    )

    file.write(
        f"Validation images: "
        f"{len(val_features)}\n"
    )

    file.write(
        f"Test images: "
        f"{len(test_features)}\n"
    )

    file.write(
        f"OOD images: "
        f"{len(ood_features)}\n\n"
    )

    file.write(
        f"AUROC: "
        f"{auroc:.6f}\n"
    )

    file.write(
        f"FPR95: "
        f"{fpr95:.6f}\n"
    )

    file.write(
        f"FPR95 threshold: "
        f"{fpr95_threshold:.6f}\n\n"
    )

    file.write(
        f"Nearest-class agreement: "
        f"{nearest_class_accuracy:.6f}\n\n"
    )

    file.write(
        f"Validation 95th percentile threshold: "
        f"{threshold_95:.6f}\n"
    )

    file.write(
        f"Test false OOD rate @95th: "
        f"{test_fpr_95:.6f}\n"
    )

    file.write(
        f"OOD detection rate @95th: "
        f"{ood_tpr_95:.6f}\n\n"
    )

    file.write(
        f"Validation 99th percentile threshold: "
        f"{threshold_99:.6f}\n"
    )

    file.write(
        f"Test false OOD rate @99th: "
        f"{test_fpr_99:.6f}\n"
    )

    file.write(
        f"OOD detection rate @99th: "
        f"{ood_tpr_99:.6f}\n"
    )


print()
print("=" * 70)
print("Evaluation saved to:")
print(results_file)
print("=" * 70)