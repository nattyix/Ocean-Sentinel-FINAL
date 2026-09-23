"""Calibrate confidence scores for the trained Ocean Sentinel CV model.

Calibration is learned ONLY from the validation set.
The test set remains untouched for final evaluation.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from torchvision import datasets, transforms

from app.services.inference.model_loader import load_cv_bundle
from ml.cv.dataset import IMAGE_SIZE


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

VAL_DIR = (
    PROJECT_ROOT
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
    / "2. Validation"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "models"
    / "artifacts"
    / "cv"
    / "calibration"
)

OUTPUT_FILE = OUTPUT_DIR / "calibration.json"


# ---------------------------------------------------------------------------
# Same preprocessing used by model evaluation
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
    print(f"Validation directory: {VAL_DIR}")

    dataset = datasets.ImageFolder(
        str(VAL_DIR),
        transform=EVAL_TRANSFORM,
    )

    print(f"Validation images: {len(dataset)}")
    print("Collecting validation predictions...")

    device = torch.device("cpu")
    model.to(device)
    model.eval()

    logits_list: list[np.ndarray] = []
    labels_list: list[int] = []

    with torch.no_grad():
        for index in range(len(dataset)):
            image, label = dataset[index]

            image = image.unsqueeze(0).to(device)

            logits = model(image)

            logits_list.append(logits.cpu().numpy()[0])
            labels_list.append(label)

            if (index + 1) % 1000 == 0:
                print(
                    f"  Processed "
                    f"{index + 1}/{len(dataset)} images"
                )

    logits = np.asarray(logits_list)
    labels = np.asarray(labels_list)

    print()
    print("Fitting temperature calibration...")

    # -----------------------------------------------------------------------
    # Temperature scaling
    #
    # We find a single temperature T that converts:
    #
    #     softmax(logits)
    #
    # into:
    #
    #     softmax(logits / T)
    #
    # LogisticRegression with one feature is used to learn the calibration
    # temperature from validation predictions.
    # -----------------------------------------------------------------------

    temperatures = np.linspace(0.5, 5.0, 451)

    best_temperature = 1.0
    best_nll = float("inf")

    for temperature in temperatures:
        scaled_logits = logits / temperature

        log_probs = (
            scaled_logits
            - np.logaddexp.reduce(scaled_logits, axis=1, keepdims=True)
        )

        nll = -np.mean(
            log_probs[np.arange(len(labels)), labels]
        )

        if nll < best_nll:
            best_nll = float(nll)
            best_temperature = float(temperature)

    print(f"Best temperature: {best_temperature:.3f}")
    print(f"Validation NLL: {best_nll:.6f}")

    # -----------------------------------------------------------------------
    # Compare raw and calibrated confidence
    # -----------------------------------------------------------------------

    raw_probs = torch.softmax(
        torch.tensor(logits),
        dim=1,
    ).numpy()

    calibrated_probs = torch.softmax(
        torch.tensor(logits / best_temperature),
        dim=1,
    ).numpy()

    raw_confidence = raw_probs.max(axis=1)
    calibrated_confidence = calibrated_probs.max(axis=1)

    predictions = raw_probs.argmax(axis=1)
    correct = predictions == labels

    print()
    print("========================================")
    print("CALIBRATION RESULTS")
    print("========================================")

    print(
        f"Correct predictions: "
        f"{correct.sum()}/{len(correct)}"
    )

    print(
        f"Raw average confidence: "
        f"{raw_confidence.mean() * 100:.2f}%"
    )

    print(
        f"Calibrated average confidence: "
        f"{calibrated_confidence.mean() * 100:.2f}%"
    )

    print(
        f"Raw confidence on correct predictions: "
        f"{raw_confidence[correct].mean() * 100:.2f}%"
    )

    print(
        f"Calibrated confidence on correct predictions: "
        f"{calibrated_confidence[correct].mean() * 100:.2f}%"
    )

    if (~correct).any():
        print(
            f"Raw confidence on wrong predictions: "
            f"{raw_confidence[~correct].mean() * 100:.2f}%"
        )

        print(
            f"Calibrated confidence on wrong predictions: "
            f"{calibrated_confidence[~correct].mean() * 100:.2f}%"
        )

    # -----------------------------------------------------------------------
    # Save calibration configuration
    # -----------------------------------------------------------------------

    calibration = {
        "engine": "cv",
        "model_version": bundle.metadata.version,
        "method": "temperature_scaling",
        "temperature": best_temperature,
        "validation_images": len(dataset),
        "validation_nll": best_nll,
        "raw_average_confidence": float(raw_confidence.mean()),
        "calibrated_average_confidence": float(
            calibrated_confidence.mean()
        ),
        "raw_correct_confidence": float(
            raw_confidence[correct].mean()
        ),
        "calibrated_correct_confidence": float(
            calibrated_confidence[correct].mean()
        ),
        "raw_wrong_confidence": (
            float(raw_confidence[~correct].mean())
            if (~correct).any()
            else None
        ),
        "calibrated_wrong_confidence": (
            float(calibrated_confidence[~correct].mean())
            if (~correct).any()
            else None
        ),
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            calibration,
            file,
            indent=2,
        )

    print()
    print(f"Saved calibration: {OUTPUT_FILE}")
    print("CALIBRATION SUCCESS")


if __name__ == "__main__":
    main()