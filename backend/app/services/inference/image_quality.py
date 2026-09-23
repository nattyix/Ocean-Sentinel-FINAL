"""Image quality assessment for Ocean Sentinel CV inference.

Provides lightweight, model-independent checks for uploaded images:
blur, brightness, contrast, and resolution.

This module does not modify the trained CV model.
"""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------

MIN_WIDTH = 224
MIN_HEIGHT = 224

BLUR_WARNING_THRESHOLD = 106.0
BLUR_POOR_THRESHOLD = 30.0

BRIGHTNESS_LOW_THRESHOLD = 78.0
BRIGHTNESS_HIGH_THRESHOLD = 162.0

CONTRAST_WARNING_THRESHOLD = 11.0
CONTRAST_POOR_THRESHOLD = 9.0


def assess_image_quality(image: Image.Image) -> dict:
    """Assess basic visual quality of an uploaded image.

    Returns diagnostic metrics and an overall quality status.

    Status:
        good    -> image passes all checks
        warning -> image has a potentially problematic characteristic
        poor    -> image is likely unsuitable for reliable inference
    """

    rgb = image.convert("RGB")
    width, height = rgb.size

    image_array = np.asarray(rgb)

    gray = cv2.cvtColor(
        image_array,
        cv2.COLOR_RGB2GRAY,
    )

    # Variance of the Laplacian is a common lightweight blur indicator.
    blur_score = float(
        cv2.Laplacian(gray, cv2.CV_64F).var()
    )

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))

    issues: list[str] = []
    warnings: list[str] = []

    # -----------------------------------------------------------------------
    # Resolution
    # -----------------------------------------------------------------------

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        issues.append(
            f"Low resolution: {width}x{height}. "
            f"Minimum recommended size is {MIN_WIDTH}x{MIN_HEIGHT}."
        )

    # -----------------------------------------------------------------------
    # Blur
    # -----------------------------------------------------------------------

    if blur_score < BLUR_POOR_THRESHOLD:
        issues.append(
            f"Image may be severely blurry "
            f"(blur score {blur_score:.1f})."
        )
    elif blur_score < BLUR_WARNING_THRESHOLD:
        warnings.append(
            f"Image may be somewhat blurry "
            f"(blur score {blur_score:.1f})."
        )

    # -----------------------------------------------------------------------
    # Brightness
    # -----------------------------------------------------------------------

    if brightness < BRIGHTNESS_LOW_THRESHOLD:
        issues.append(
            f"Image is very dark "
            f"(brightness {brightness:.1f}/255)."
        )
    elif brightness > BRIGHTNESS_HIGH_THRESHOLD:
        issues.append(
            f"Image is very bright or overexposed "
            f"(brightness {brightness:.1f}/255)."
        )

    # -----------------------------------------------------------------------
    # Contrast
    # -----------------------------------------------------------------------

    if contrast < CONTRAST_POOR_THRESHOLD:
        issues.append(
            f"Image has very low contrast "
            f"(contrast {contrast:.1f})."
        )
    elif contrast < CONTRAST_WARNING_THRESHOLD:
        warnings.append(
            f"Image has relatively low contrast "
            f"(contrast {contrast:.1f})."
        )

    # -----------------------------------------------------------------------
    # Overall status
    # -----------------------------------------------------------------------

    if issues:
        status = "poor"
    elif warnings:
        status = "warning"
    else:
        status = "good"

    return {
        "status": status,
        "width": width,
        "height": height,
        "blur_score": blur_score,
        "brightness": brightness,
        "contrast": contrast,
        "issues": issues,
        "warnings": warnings,
    }