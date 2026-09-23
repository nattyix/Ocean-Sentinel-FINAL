from pathlib import Path

import numpy as np


# Paths
BACKEND_DIR = Path(__file__).resolve().parent

FEATURES_PATH = (
    BACKEND_DIR
    / "models"
    / "artifacts"
    / "cv"
    / "ood"
    / "ood_features.npy"
)

STATS_PATH = (
    BACKEND_DIR
    / "models"
    / "artifacts"
    / "cv"
    / "ood"
    / "ood_detector_stats.npz"
)

IMAGE_DIR = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "ood_source"
)


# Thresholds
KNOWN_THRESHOLD = 1.4859
UNKNOWN_THRESHOLD = 1.6574


# Load data
features = np.load(FEATURES_PATH)

stats = np.load(STATS_PATH)

class_means = stats["class_means"]
class_variances = stats["class_variances"]


# Calculate class-conditional distances
distances = []

for class_index in range(4):
    diff = features - class_means[class_index]

    standardized_squared = (
        diff * diff
    ) / class_variances[class_index]

    distance = np.sqrt(
        np.mean(
            standardized_squared,
            axis=1,
        )
    )

    distances.append(distance)


all_distances = np.stack(
    distances,
    axis=1,
)

scores = np.min(
    all_distances,
    axis=1,
)


# Get image files
valid_extensions = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".webp",
}

files = sorted(
    p
    for p in IMAGE_DIR.iterdir()
    if p.is_file()
    and p.suffix.lower() in valid_extensions
)


print("=" * 70)
print("FINDING UNCERTAIN OOD IMAGES")
print("=" * 70)

print(f"Images found:    {len(files)}")
print(f"Features found:  {len(scores)}")

if len(files) != len(scores):
    raise ValueError(
        f"Image/feature mismatch: "
        f"{len(files)} images vs {len(scores)} features"
    )


uncertain = []

for index, score in enumerate(scores):
    if KNOWN_THRESHOLD <= score < UNKNOWN_THRESHOLD:
        uncertain.append(
            (
                files[index].name,
                float(score),
            )
        )


print()
print(
    f"UNCERTAIN images found: {len(uncertain)}"
)

print()

for filename, score in uncertain:
    print(
        f"{filename:<30} "
        f"score = {score:.4f}"
    )


print()
print("=" * 70)