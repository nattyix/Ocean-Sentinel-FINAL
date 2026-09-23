from pathlib import Path
import math

import cv2
import numpy as np


BACKEND_DIR = Path(__file__).resolve().parent

TEST_DIR = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
    / "3. Testing"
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


def make_grid(image_paths, title, output_name, columns=5):
    image_paths = list(image_paths)

    if not image_paths:
        print(f"No images found for {title}")
        return

    cell_w = 224
    cell_h = 270

    rows = math.ceil(len(image_paths) / columns)

    grid = np.ones(
        (rows * cell_h + 70, columns * cell_w, 3),
        dtype=np.uint8
    ) * 255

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

    for i, image_path in enumerate(image_paths):
        image = cv2.imread(str(image_path))

        if image is None:
            continue

        image = cv2.resize(image, (cell_w, cell_w))

        x = (i % columns) * cell_w
        y = 70 + (i // columns) * cell_h

        grid[y:y + cell_w, x:x + cell_w] = image

        filename = image_path.name[:28]

        cv2.putText(
            grid,
            filename,
            (x + 5, y + 255),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.38,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

    output_path = OUTPUT_DIR / output_name
    cv2.imwrite(str(output_path), grid)

    print(f"Created: {output_path}")


def get_random_images(class_number):
    class_dir = TEST_DIR / class_number

    if not class_dir.exists():
        print(f"Missing directory: {class_dir}")
        return []

    images = []

    for extension in ["*.jpg", "*.JPG", "*.jpeg", "*.JPEG", "*.png", "*.PNG"]:
        images.extend(class_dir.glob(extension))

    images = sorted(set(images))

    rng = np.random.default_rng(42)

    if len(images) > 20:
        indices = rng.choice(len(images), size=20, replace=False)
        images = [images[i] for i in indices]

    return images


print("=" * 70)
print("CV CORRECT CLASS VISUAL INSPECTION")
print("=" * 70)
print()
print(f"Test directory: {TEST_DIR}")
print()

b2_images = get_random_images("2")
b3_images = get_random_images("3")

print(f"Beaufort 2 images selected: {len(b2_images)}")
print(f"Beaufort 3 images selected: {len(b3_images)}")
print()

make_grid(
    b2_images,
    "Random Beaufort 2 Test Images",
    "05_b2_test_examples.jpg",
)

make_grid(
    b3_images,
    "Random Beaufort 3 Test Images",
    "06_b3_test_examples.jpg",
)

print()
print("=" * 70)
print("COMPLETE")
print("=" * 70)