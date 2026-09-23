from pathlib import Path
import math

import cv2
import numpy as np
import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent

CSV_PATH = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "misclassified_images.csv"
)

OUTPUT_DIR = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "visual_inspection"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(CSV_PATH)


def resolve_image_path(value):
    path = Path(str(value))

    if path.is_absolute() and path.exists():
        return path

    candidates = [
        BACKEND_DIR.parent / path,
        BACKEND_DIR / path,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return None


def make_grid(data, title, output_name, n_images=20, columns=5):
    data = data.sample(
        n=min(n_images, len(data)),
        random_state=42
    ).reset_index(drop=True)

    if len(data) == 0:
        print(f"Skipping {title}: no images found.")
        return

    cell_w = 224
    cell_h = 270

    rows = math.ceil(len(data) / columns)

    grid = np.ones(
        (rows * cell_h + 70, columns * cell_w, 3),
        dtype=np.uint8
    ) * 255

    # Title
    cv2.putText(
        grid,
        title,
        (10, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (0, 0, 0),
        2,
        cv2.LINE_AA,
    )

    for i, row in data.iterrows():
        image_path = resolve_image_path(row["image_path"])

        if image_path is None:
            continue

        image = cv2.imread(str(image_path))

        if image is None:
            continue

        image = cv2.resize(image, (cell_w, cell_w))

        x = (i % columns) * cell_w
        y = 70 + (i // columns) * cell_h

        grid[y:y + cell_w, x:x + cell_w] = image

        confidence = float(row["confidence"]) * 100

        label = (
            f"Conf: {confidence:.1f}%"
        )

        cv2.putText(
            grid,
            label,
            (x + 5, y + 242),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

        filename = image_path.name[:28]

        cv2.putText(
            grid,
            filename,
            (x + 5, y + 260),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.38,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

    output_path = OUTPUT_DIR / output_name

    cv2.imwrite(str(output_path), grid)

    print(f"Created: {output_path}")


print("=" * 70)
print("CV ERROR VISUAL INSPECTION")
print("=" * 70)
print()
print(f"Total error records: {len(df)}")
print(f"Output directory: {OUTPUT_DIR}")
print()


# ---------------------------------------------------------
# 1. Correctly classified B2
# ---------------------------------------------------------

b2_correct = df[
    (df["true_class"] == "beaufort_2")
    & (df["predicted_class"] == "beaufort_2")
]

make_grid(
    b2_correct,
    "Correctly Classified Beaufort 2",
    "01_b2_correct.jpg",
)


# ---------------------------------------------------------
# 2. Correctly classified B3
# ---------------------------------------------------------

b3_correct = df[
    (df["true_class"] == "beaufort_3")
    & (df["predicted_class"] == "beaufort_3")
]

make_grid(
    b3_correct,
    "Correctly Classified Beaufort 3",
    "02_b3_correct.jpg",
)


# ---------------------------------------------------------
# 3. B2 -> B3 errors
# ---------------------------------------------------------

b2_b3 = df[
    (df["true_class"] == "beaufort_2")
    & (df["predicted_class"] == "beaufort_3")
]

make_grid(
    b2_b3,
    "Errors: True Beaufort 2 -> Predicted Beaufort 3",
    "03_b2_to_b3.jpg",
)


# ---------------------------------------------------------
# 4. B3 -> B2 errors
# ---------------------------------------------------------

b3_b2 = df[
    (df["true_class"] == "beaufort_3")
    & (df["predicted_class"] == "beaufort_2")
]

make_grid(
    b3_b2,
    "Errors: True Beaufort 3 -> Predicted Beaufort 2",
    "04_b3_to_b2.jpg",
)


print()
print("=" * 70)
print("VISUAL INSPECTION COMPLETE")
print("=" * 70)
print()
print("Open the four JPG files in:")
print(OUTPUT_DIR)