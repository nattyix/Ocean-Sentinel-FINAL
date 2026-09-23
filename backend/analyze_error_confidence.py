from pathlib import Path

import cv2
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent

CSV_PATH = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "misclassified_images.csv"
)


# ---------------------------------------------------------------------
# Load error data
# ---------------------------------------------------------------------

df = pd.read_csv(CSV_PATH)

print("=" * 70)
print("CV ERROR CONFIDENCE + IMAGE QUALITY ANALYSIS")
print("=" * 70)

print()
print(f"Total errors: {len(df)}")


# ---------------------------------------------------------------------
# Overall confidence analysis
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("OVERALL ERROR CONFIDENCE")
print("=" * 70)

print()
print(
    f"Mean predicted confidence: "
    f"{df['confidence'].mean() * 100:.2f}%"
)

print(
    f"Median predicted confidence: "
    f"{df['confidence'].median() * 100:.2f}%"
)

print(
    f"Minimum confidence: "
    f"{df['confidence'].min() * 100:.2f}%"
)

print(
    f"Maximum confidence: "
    f"{df['confidence'].max() * 100:.2f}%"
)


for threshold in [0.50, 0.60, 0.70, 0.80, 0.90, 0.95]:

    count = int(
        (df["confidence"] >= threshold).sum()
    )

    percentage = (
        count / len(df) * 100
    )

    print(
        f"Errors with confidence >= "
        f"{threshold * 100:.0f}%: "
        f"{count} ({percentage:.2f}%)"
    )


# ---------------------------------------------------------------------
# B3 -> B2 analysis
# ---------------------------------------------------------------------

b3_b2 = df[
    (df["true_class"] == "beaufort_3")
    & (df["predicted_class"] == "beaufort_2")
].copy()


print()
print("=" * 70)
print("B3 -> B2 ERROR ANALYSIS")
print("=" * 70)

print()
print(
    f"B3 -> B2 errors: {len(b3_b2)}"
)

print(
    f"Mean confidence: "
    f"{b3_b2['confidence'].mean() * 100:.2f}%"
)

print(
    f"Median confidence: "
    f"{b3_b2['confidence'].median() * 100:.2f}%"
)

print(
    f"Minimum confidence: "
    f"{b3_b2['confidence'].min() * 100:.2f}%"
)

print(
    f"Maximum confidence: "
    f"{b3_b2['confidence'].max() * 100:.2f}%"
)


for threshold in [0.50, 0.60, 0.70, 0.80, 0.90, 0.95]:

    count = int(
        (b3_b2["confidence"] >= threshold).sum()
    )

    percentage = (
        count / len(b3_b2) * 100
    )

    print(
        f"B3 -> B2 errors with confidence >= "
        f"{threshold * 100:.0f}%: "
        f"{count} ({percentage:.2f}%)"
    )


# ---------------------------------------------------------------------
# Image quality calculation
# ---------------------------------------------------------------------

def calculate_image_quality(image_path: Path):

    image = cv2.imread(str(image_path))

    if image is None:
        return None

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY,
    )

    blur_score = float(
        cv2.Laplacian(
            gray,
            cv2.CV_64F,
        ).var()
    )

    brightness = float(
        gray.mean()
    )

    contrast = float(
        gray.std()
    )

    return {
        "blur_score": blur_score,
        "brightness": brightness,
        "contrast": contrast,
    }


# ---------------------------------------------------------------------
# Locate images
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("CALCULATING IMAGE QUALITY FOR B3 -> B2 ERRORS")
print("=" * 70)

quality_results = []

for _, row in b3_b2.iterrows():

    image_path = Path(
        str(row["image_path"])
    )

    # Handle paths stored relative to project root
    if not image_path.is_absolute():

        candidates = [
            BACKEND_DIR.parent / image_path,
            BACKEND_DIR / image_path,
        ]

        for candidate in candidates:

            if candidate.exists():
                image_path = candidate
                break

    if not image_path.exists():
        continue

    quality = calculate_image_quality(
        image_path
    )

    if quality is None:
        continue

    quality_results.append(
        {
            "image": image_path.name,
            "confidence": float(row["confidence"]),
            **quality,
        }
    )


quality_df = pd.DataFrame(
    quality_results
)


# ---------------------------------------------------------------------
# Quality statistics
# ---------------------------------------------------------------------

if len(quality_df) > 0:

    print()
    print(
        f"Images successfully analyzed: "
        f"{len(quality_df)}"
    )

    print()

    print(
        f"Mean blur score: "
        f"{quality_df['blur_score'].mean():.2f}"
    )

    print(
        f"Median blur score: "
        f"{quality_df['blur_score'].median():.2f}"
    )

    print(
        f"Mean brightness: "
        f"{quality_df['brightness'].mean():.2f}"
    )

    print(
        f"Mean contrast: "
        f"{quality_df['contrast'].mean():.2f}"
    )

    print()
    print("Lowest-blur B3 -> B2 examples:")
    print()

    lowest_blur = (
        quality_df
        .sort_values("blur_score")
        .head(10)
    )

    print(
        lowest_blur.to_string(
            index=False
        )
    )

    print()
    print("Highest-confidence B3 -> B2 examples:")
    print()

    highest_confidence = (
        quality_df
        .sort_values(
            "confidence",
            ascending=False,
        )
        .head(10)
    )

    print(
        highest_confidence.to_string(
            index=False
        )
    )

else:

    print()
    print(
        "No B3 -> B2 images could be located."
    )


# ---------------------------------------------------------------------
# Final interpretation
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)

print(
    """
This analysis is intended to determine whether the dominant
B3 -> B2 errors are caused primarily by:

1. high-confidence model confusion,
2. poor image quality,
3. or difficult visual boundaries between neighbouring
   Beaufort classes.

The result will guide the next training experiment.
"""
)