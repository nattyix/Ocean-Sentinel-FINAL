"""Computer Vision Engine — inference service.

Accepts raw image bytes, runs the classifier, and returns a Grad-CAM
overlay as a base64 PNG so the frontend can display it inline without a
second round-trip to fetch a file.
"""

from __future__ import annotations

import base64
import io
import json
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision import transforms

from app.schemas.prediction import CVPredictionResponse
from app.services.inference.model_loader import load_cv_bundle
from app.services.inference.image_quality import assess_image_quality
from ml.cv.dataset import IMAGE_SIZE, denormalize
from ml.cv.gradcam import GradCAM, get_mobilenet_target_layer, overlay_heatmap


# ---------------------------------------------------------------------
# OOD detector
# ---------------------------------------------------------------------

_OOD_DIR = (
    Path(__file__).resolve().parents[3]
    / "models"
    / "artifacts"
    / "cv"
    / "ood"
)

_OOD_METADATA_PATH = _OOD_DIR / "ood_detector.json"
_OOD_STATS_PATH = _OOD_DIR / "ood_detector_stats.npz"


def _load_ood_detector():
    """Load the fitted class-conditional OOD detector."""

    with open(
        _OOD_METADATA_PATH,
        "r",
        encoding="utf-8",
    ) as f:
        metadata = json.load(f)

    stats = np.load(_OOD_STATS_PATH)

    return {
        "metadata": metadata,
        "class_means": stats["class_means"],
        "class_variances": stats["class_variances"],
    }


_OOD_DETECTOR = _load_ood_detector()


def _calculate_ood_score(feature_vector: np.ndarray):
    """
    Calculate the class-conditional standardized distance.

    Returns:
        ood_score: minimum distance to any known Beaufort class
        nearest_class: closest Beaufort class
        ood_status: KNOWN / UNCERTAIN / UNKNOWN
    """

    class_means = _OOD_DETECTOR["class_means"]
    class_variances = _OOD_DETECTOR["class_variances"]
    metadata = _OOD_DETECTOR["metadata"]

    distances = []

    for class_index in range(len(class_means)):
        diff = feature_vector - class_means[class_index]

        standardized_squared = (
            diff * diff
        ) / class_variances[class_index]

        distance = float(
            np.sqrt(
                np.mean(standardized_squared)
            )
        )

        distances.append(distance)

    nearest_index = int(np.argmin(distances))
    ood_score = distances[nearest_index]

    thresholds = metadata["thresholds"]

    known_threshold = float(
        thresholds["known_max"]
    )

    unknown_threshold = float(
        thresholds["unknown_min"]
    )

    if ood_score < known_threshold:
        ood_status = "KNOWN"
    elif ood_score < unknown_threshold:
        ood_status = "UNCERTAIN"
    else:
        ood_status = "UNKNOWN"

    class_names = metadata["classes"]

    return (
        ood_score,
        class_names[nearest_index],
        ood_status,
    )


# ---------------------------------------------------------------------
# Image preprocessing
# ---------------------------------------------------------------------

_NORMALIZE_MEAN = [0.485, 0.456, 0.406]
_NORMALIZE_STD = [0.229, 0.224, 0.225]

_TRANSFORM = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(
            _NORMALIZE_MEAN,
            _NORMALIZE_STD,
        ),
    ]
)


# ---------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------

def predict(image_bytes: bytes) -> CVPredictionResponse:
    started = time.perf_counter()

    bundle = load_cv_bundle()

    image = Image.open(
        io.BytesIO(image_bytes)
    ).convert("RGB")

    # Image quality assessment
    image_quality = assess_image_quality(image)

    tensor = _TRANSFORM(image).unsqueeze(0)

    # --------------------------------------------------------------
    # Grad-CAM + classification
    # --------------------------------------------------------------

    cam = GradCAM(
        bundle.model,
        get_mobilenet_target_layer(bundle.model),
    )

    result = cam(tensor)

    with torch.no_grad():
        probs = (
            torch.softmax(
                bundle.model(tensor),
                dim=1,
            )
            .squeeze(0)
            .tolist()
        )

    predicted_class = bundle.class_names[
        result.predicted_class
    ]

    probability_distribution = dict(
        zip(
            bundle.class_names,
            probs,
            strict=True,
        )
    )

    # --------------------------------------------------------------
    # Deep feature extraction for OOD detection
    # --------------------------------------------------------------

    with torch.no_grad():
        feature_map = bundle.model.features(tensor)

        feature_vector = (
            torch.nn.functional
            .adaptive_avg_pool2d(
                feature_map,
                (1, 1),
            )
            .flatten(1)
            .squeeze(0)
            .cpu()
            .numpy()
            .astype(np.float32)
        )

    (
        ood_score,
        ood_nearest_class,
        ood_status,
    ) = _calculate_ood_score(feature_vector)

    # --------------------------------------------------------------
    # Grad-CAM heatmap
    # --------------------------------------------------------------

    rgb = (
        denormalize(
            tensor.squeeze(0)
        )
        .permute(1, 2, 0)
        .numpy()
        * 255
    ).astype(np.uint8)

    overlay = overlay_heatmap(
        rgb,
        result.heatmap,
    )

    buffer = io.BytesIO()

    Image.fromarray(overlay).save(
        buffer,
        format="PNG",
    )

    heatmap_base64 = base64.b64encode(
        buffer.getvalue()
    ).decode("utf-8")

    # --------------------------------------------------------------
    # Timing
    # --------------------------------------------------------------

    elapsed_ms = (
        time.perf_counter() - started
    ) * 1000

    # --------------------------------------------------------------
    # Response
    # --------------------------------------------------------------

    return CVPredictionResponse(
        predicted_class=predicted_class,
        probability_distribution=probability_distribution,
        gradcam_heatmap_base64=heatmap_base64,
        confidence=result.confidence,
        processing_time_ms=elapsed_ms,
        model_version=bundle.metadata.version,
        is_preliminary=bundle.metadata.is_preliminary,
        preliminary_note=bundle.metadata.preliminary_note,
        image_quality=image_quality,
        ood_score=ood_score,
        ood_status=ood_status,
        ood_nearest_class=ood_nearest_class,
    )