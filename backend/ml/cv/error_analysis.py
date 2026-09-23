"""Error analysis for the trained Ocean Sentinel CV model.

Runs the saved CV model over the full MU-SSiD test set and records
misclassified images, predicted classes, confidence, and file paths.
"""

from __future__ import annotations

import csv
from pathlib import Path

import torch
from torchvision import datasets, transforms

from app.services.inference.model_loader import load_cv_bundle
from ml.cv.dataset import IMAGE_SIZE


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

TEST_DIR = (
    PROJECT_ROOT
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
    / "3. Testing"
)

OUTPUT_DIR = PROJECT_ROOT / "models" / "artifacts" / "cv" / "error_analysis"


# ---------------------------------------------------------------------------
# Same preprocessing used during evaluation
# ---------------------------------------------------------------------------

EVAL_TRANSFORM = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(
            [0.485, 0.456, 0.406],
            [0.229, 0.224, 0.225],
        ),
    ]
)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading latest trained CV model...")
    bundle = load_cv_bundle()

    model = bundle.model
    class_names = bundle.class_names

    print(f"Model version: {bundle.metadata.version}")
    print(f"Classes: {class_names}")
    print(f"Test directory: {TEST_DIR}")

    dataset = datasets.ImageFolder(
        str(TEST_DIR),
        transform=EVAL_TRANSFORM,
    )

    print(f"Test images: {len(dataset)}")
    print("Running inference...")

    device = torch.device("cpu")
    model.to(device)
    model.eval()

    errors: list[dict] = []

    with torch.no_grad():
        for index in range(len(dataset)):
            image, true_label = dataset[index]

            image = image.unsqueeze(0).to(device)

            logits = model(image)
            probabilities = torch.softmax(logits, dim=1)[0]

            predicted_label = int(torch.argmax(probabilities).item())
            confidence = float(probabilities[predicted_label].item())

            if predicted_label != true_label:
                image_path, _ = dataset.samples[index]

                errors.append(
                    {
                        "image_path": image_path,
                        "true_class": class_names[true_label],
                        "predicted_class": class_names[predicted_label],
                        "confidence": confidence,
                        "true_probability": float(
                            probabilities[true_label].item()
                        ),
                    }
                )

            if (index + 1) % 500 == 0:
                print(f"  Processed {index + 1}/{len(dataset)} images")

    # Highest-confidence mistakes first.
    errors.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )

    output_csv = OUTPUT_DIR / "misclassified_images.csv"

    with output_csv.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "image_path",
                "true_class",
                "predicted_class",
                "confidence",
                "true_probability",
            ],
        )

        writer.writeheader()
        writer.writerows(errors)

    print()
    print("========================================")
    print("ERROR ANALYSIS COMPLETE")
    print("========================================")
    print(f"Total test images: {len(dataset)}")
    print(f"Misclassified images: {len(errors)}")
    print(
        f"Test accuracy: "
        f"{1 - len(errors) / len(dataset):.4f}"
    )
    print(f"Saved report: {output_csv}")

    print()
    print("Top 20 highest-confidence mistakes:")

    for i, error in enumerate(errors[:20], start=1):
        print(
            f"{i:02d}. "
            f"{error['true_class']} -> "
            f"{error['predicted_class']} "
            f"(confidence={error['confidence']:.4f})"
        )


if __name__ == "__main__":
    main()