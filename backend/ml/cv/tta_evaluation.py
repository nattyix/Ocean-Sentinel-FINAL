"""Test-time augmentation evaluation for the Ocean Sentinel CV model.

Compares the standard single-view prediction against a simple
test-time augmentation (TTA) strategy using the original image
and its horizontal flip.

This script is evaluation-only. It does not modify the trained
model, registry, calibration artifact, API, or dashboard.
"""

from __future__ import annotations

import json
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

CALIBRATION_PATH = (
    PROJECT_ROOT
    / "models"
    / "artifacts"
    / "cv"
    / "calibration"
    / "calibration.json"
)


# ---------------------------------------------------------------------------
# Evaluation preprocessing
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


def load_temperature(model_version: str) -> float:
    """Load temperature only when it belongs to the current model."""

    if not CALIBRATION_PATH.exists():
        return 1.0

    with CALIBRATION_PATH.open("r", encoding="utf-8") as file:
        calibration = json.load(file)

    if calibration.get("model_version") != model_version:
        return 1.0

    temperature = float(calibration.get("temperature", 1.0))

    if temperature <= 0:
        return 1.0

    return temperature


def main() -> None:
    print("Loading latest trained CV model...")
    bundle = load_cv_bundle()

    model = bundle.model
    class_names = bundle.class_names
    temperature = load_temperature(bundle.metadata.version)

    print(f"Model version: {bundle.metadata.version}")
    print(f"Classes: {class_names}")
    print(f"Temperature: {temperature:.3f}")
    print(f"Test directory: {TEST_DIR}")

    dataset = datasets.ImageFolder(
        str(TEST_DIR),
        transform=EVAL_TRANSFORM,
    )

    print(f"Test images: {len(dataset)}")
    print("Running standard + TTA inference...")

    device = torch.device("cpu")
    model.to(device)
    model.eval()

    correct_standard = 0
    correct_tta = 0

    confusion_standard = torch.zeros(
        len(class_names),
        len(class_names),
        dtype=torch.int64,
    )

    confusion_tta = torch.zeros(
        len(class_names),
        len(class_names),
        dtype=torch.int64,
    )

    standard_confidences: list[float] = []
    tta_confidences: list[float] = []

    with torch.no_grad():
        for index in range(len(dataset)):
            image, true_label = dataset[index]
            image = image.unsqueeze(0).to(device)

            # ---------------------------------------------------------------
            # Standard single-view prediction
            # ---------------------------------------------------------------

            standard_logits = model(image)
            standard_probs = torch.softmax(
                standard_logits / temperature,
                dim=1,
            )[0]

            standard_prediction = int(
                torch.argmax(standard_probs).item()
            )

            standard_confidence = float(
                standard_probs[standard_prediction].item()
            )

            standard_confidences.append(standard_confidence)

            confusion_standard[true_label, standard_prediction] += 1

            if standard_prediction == true_label:
                correct_standard += 1

            # ---------------------------------------------------------------
            # TTA: original + horizontal flip
            # ---------------------------------------------------------------

            flipped_image = torch.flip(
                image,
                dims=[3],
            )

            flipped_logits = model(flipped_image)

            averaged_logits = (
                standard_logits + flipped_logits
            ) / 2.0

            tta_probs = torch.softmax(
                averaged_logits / temperature,
                dim=1,
            )[0]

            tta_prediction = int(
                torch.argmax(tta_probs).item()
            )

            tta_confidence = float(
                tta_probs[tta_prediction].item()
            )

            tta_confidences.append(tta_confidence)

            confusion_tta[true_label, tta_prediction] += 1

            if tta_prediction == true_label:
                correct_tta += 1

            if (index + 1) % 500 == 0:
                print(
                    f"  Processed "
                    f"{index + 1}/{len(dataset)} images"
                )

    total = len(dataset)

    standard_accuracy = correct_standard / total
    tta_accuracy = correct_tta / total

    print()
    print("========================================")
    print("TTA EVALUATION COMPLETE")
    print("========================================")

    print()
    print("STANDARD MODEL")
    print("----------------------------------------")
    print(f"Correct: {correct_standard}/{total}")
    print(f"Accuracy: {standard_accuracy:.4f}")
    print(
        f"Average calibrated confidence: "
        f"{sum(standard_confidences) / total:.4f}"
    )

    print()
    print("TTA MODEL")
    print("----------------------------------------")
    print(f"Correct: {correct_tta}/{total}")
    print(f"Accuracy: {tta_accuracy:.4f}")
    print(
        f"Average calibrated confidence: "
        f"{sum(tta_confidences) / total:.4f}"
    )

    print()
    print("ACCURACY CHANGE")
    print("----------------------------------------")
    print(
        f"{(tta_accuracy - standard_accuracy) * 100:+.2f} "
        f"percentage points"
    )

    print()
    print("STANDARD CONFUSION MATRIX")
    print("----------------------------------------")
    print(confusion_standard)

    print()
    print("TTA CONFUSION MATRIX")
    print("----------------------------------------")
    print(confusion_tta)

    print()
    print("ADJACENT-CLASS ERRORS")
    print("----------------------------------------")

    for name, matrix in [
        ("Standard", confusion_standard),
        ("TTA", confusion_tta),
    ]:
        b1_b2 = int(matrix[0, 1])
        b2_b1 = int(matrix[1, 0])
        b2_b3 = int(matrix[1, 2])
        b3_b2 = int(matrix[2, 1])

        print(
            f"{name}: "
            f"B1->B2={b1_b2}, "
            f"B2->B1={b2_b1}, "
            f"B2->B3={b2_b3}, "
            f"B3->B2={b3_b2}"
        )


if __name__ == "__main__":
    main()