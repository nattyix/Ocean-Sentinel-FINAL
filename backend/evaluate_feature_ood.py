from pathlib import Path

import numpy as np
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
print("CLASS-CONDITIONAL FEATURE OOD EVALUATION")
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
# Recover validation/test labels from folder structure
#
# The feature extraction script processes files in sorted order.
# We reproduce that ordering here so labels align with feature rows.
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
# Regularized class statistics
#
# We use diagonal covariance rather than a full 1280x1280 covariance
# matrix. This is much more stable for high-dimensional features.
#
# Statistics are learned ONLY from validation data.
# ---------------------------------------------------------------------

print()
print("Building class-conditional statistics...")

class_means = []
class_vars = []

for class_index, class_name in enumerate(CLASS_NAMES):
    class_features = val_features[val_labels == class_index]

    mean = class_features.mean(axis=0)
    variance = class_features.var(axis=0)

    # Numerical floor prevents division by zero.
    variance = np.maximum(variance, 1e-6)

    class_means.append(mean)
    class_vars.append(variance)

    print(
        f"  {class_name}: {len(class_features)} validation images"
    )

class_means = np.asarray(class_means, dtype=np.float32)
class_vars = np.asarray(class_vars, dtype=np.float32)


# ---------------------------------------------------------------------
# Class-conditional standardized distance
#
# For every image:
#
#   1. Calculate its distance to each Beaufort class.
#   2. Take the minimum distance.
#
# A large minimum distance means the image is far from ALL known
# classes and is therefore more OOD-like.
# ---------------------------------------------------------------------

def class_conditional_distance(features):
    all_distances = []

    for class_index in range(len(CLASS_NAMES)):
        mean = class_means[class_index]
        variance = class_vars[class_index]

        difference = features - mean

        standardized_squared = (
            difference * difference
        ) / variance

        distance = np.sqrt(
            np.mean(standardized_squared, axis=1)
        )

        all_distances.append(distance)

    all_distances = np.stack(all_distances, axis=1)

    minimum_distance = all_distances.min(axis=1)
    predicted_class = all_distances.argmin(axis=1)

    return minimum_distance, predicted_class, all_distances


print()
print("Calculating class-conditional distances...")

val_scores, val_nearest_class, val_all_distances = (
    class_conditional_distance(val_features)
)

test_scores, test_nearest_class, test_all_distances = (
    class_conditional_distance(test_features)
)

ood_scores, ood_nearest_class, ood_all_distances = (
    class_conditional_distance(ood_features)
)


# ---------------------------------------------------------------------
# Overall OOD discrimination
# ---------------------------------------------------------------------

y_true = np.concatenate(
    [
        np.zeros(len(test_scores), dtype=np.int32),
        np.ones(len(ood_scores), dtype=np.int32),
    ]
)

y_scores = np.concatenate(
    [
        test_scores,
        ood_scores,
    ]
)

auroc = roc_auc_score(y_true, y_scores)

fpr, tpr, thresholds = roc_curve(y_true, y_scores)

target_tpr = 0.95

valid_indices = np.where(tpr >= target_tpr)[0]

if len(valid_indices) > 0:
    index = valid_indices[0]
    fpr95 = fpr[index]
    fpr95_threshold = thresholds[index]
else:
    fpr95 = 1.0
    fpr95_threshold = float("inf")


# ---------------------------------------------------------------------
# Validation-derived thresholds
# ---------------------------------------------------------------------

threshold_95 = np.percentile(val_scores, 95)
threshold_99 = np.percentile(val_scores, 99)


def evaluate_threshold(threshold):
    test_ood = test_scores >= threshold
    external_ood = ood_scores >= threshold

    test_false_positive_rate = np.mean(test_ood)
    ood_detection_rate = np.mean(external_ood)

    return test_false_positive_rate, ood_detection_rate


test_fpr_95, ood_tpr_95 = evaluate_threshold(threshold_95)
test_fpr_99, ood_tpr_99 = evaluate_threshold(threshold_99)


# ---------------------------------------------------------------------
# Accuracy of nearest feature class
#
# This is NOT the model's classification accuracy.
# It simply checks whether the nearest feature distribution agrees
# with the known class labels.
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

print(f"Validation mean:   {val_scores.mean():.4f}")
print(f"Validation median: {np.median(val_scores):.4f}")
print(f"Validation 95th:   {threshold_95:.4f}")
print(f"Validation 99th:   {threshold_99:.4f}")

print()
print(f"Test mean distance: {test_scores.mean():.4f}")
print(f"OOD mean distance:  {ood_scores.mean():.4f}")

print()
print("Nearest-class agreement on MU-SSiD test:")
print(
    f"{nearest_class_accuracy:.4f} "
    f"({nearest_class_accuracy * 100:.2f}%)"
)

print()
print("=" * 70)
print("OOD DETECTION PERFORMANCE")
print("=" * 70)

print()
print(f"AUROC: {auroc:.4f} ({auroc * 100:.2f}%)")
print(f"FPR95: {fpr95:.4f} ({fpr95 * 100:.2f}%)")

print()
print("Validation-derived threshold: 95th percentile")
print("-" * 70)

print(f"Threshold:                   {threshold_95:.4f}")
print(
    f"MU-SSiD test false OOD rate: "
    f"{test_fpr_95:.4f} ({test_fpr_95 * 100:.2f}%)"
)
print(
    f"Places365 detection rate:    "
    f"{ood_tpr_95:.4f} ({ood_tpr_95 * 100:.2f}%)"
)

print()
print("Validation-derived threshold: 99th percentile")
print("-" * 70)

print(f"Threshold:                   {threshold_99:.4f}")
print(
    f"MU-SSiD test false OOD rate: "
    f"{test_fpr_99:.4f} ({test_fpr_99 * 100:.2f}%)"
)
print(
    f"Places365 detection rate:    "
    f"{ood_tpr_99:.4f} ({ood_tpr_99 * 100:.2f}%)"
)


# ---------------------------------------------------------------------
# Save results
# ---------------------------------------------------------------------

results_file = OOD_DIR / "class_conditional_ood_results.txt"

with results_file.open("w", encoding="utf-8") as file:
    file.write(
        "Ocean Sentinel - Class-Conditional Feature OOD Evaluation\n"
    )
    file.write("=" * 60 + "\n\n")

    file.write(f"Validation images: {len(val_features)}\n")
    file.write(f"Test images:       {len(test_features)}\n")
    file.write(f"OOD images:        {len(ood_features)}\n\n")

    file.write(f"AUROC: {auroc:.6f}\n")
    file.write(f"FPR95: {fpr95:.6f}\n")
    file.write(f"FPR95 threshold: {fpr95_threshold:.6f}\n\n")

    file.write(
        f"Nearest-class test agreement: "
        f"{nearest_class_accuracy:.6f}\n\n"
    )

    file.write(
        f"Validation 95th percentile threshold: "
        f"{threshold_95:.6f}\n"
    )
    file.write(
        f"Test false OOD rate at 95th threshold: "
        f"{test_fpr_95:.6f}\n"
    )
    file.write(
        f"OOD detection rate at 95th threshold: "
        f"{ood_tpr_95:.6f}\n\n"
    )

    file.write(
        f"Validation 99th percentile threshold: "
        f"{threshold_99:.6f}\n"
    )
    file.write(
        f"Test false OOD rate at 99th threshold: "
        f"{test_fpr_99:.6f}\n"
    )
    file.write(
        f"OOD detection rate at 99th threshold: "
        f"{ood_tpr_99:.6f}\n"
    )

print()
print("=" * 70)
print("Evaluation saved to:")
print(results_file)
print("=" * 70)