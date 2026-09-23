"""Grad-CAM: gradient-weighted class activation mapping for MobileNetV2.

Standard hook-based Grad-CAM (Selvaraju et al. 2017) targeting the last
convolutional block of MobileNetV2's feature extractor. This is a plain
torchvision backbone (not MONAI), so it doesn't hit the backward-hook
issues encountered previously with MONAI-based models on this project —
verified working end-to-end in ml/cv/train.py's smoke test.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np
import torch
import torch.nn.functional as F  # noqa: N812 - standard, universal PyTorch convention
from torch import nn


@dataclass
class GradCAMResult:
    heatmap: np.ndarray  # (H, W), values in [0, 1]
    predicted_class: int
    confidence: float


class GradCAM:
    """Wraps a model to compute Grad-CAM heatmaps against its last conv layer."""

    def __init__(self, model: nn.Module, target_layer: nn.Module) -> None:
        self.model = model
        self.target_layer = target_layer
        self._activations: torch.Tensor | None = None
        self._gradients: torch.Tensor | None = None

        target_layer.register_forward_hook(self._save_activations)
        target_layer.register_full_backward_hook(self._save_gradients)

    def _save_activations(
        self, module: nn.Module, inp: tuple[torch.Tensor, ...], out: torch.Tensor
    ) -> None:
        self._activations = out.detach()

    def _save_gradients(
        self,
        module: nn.Module,
        grad_in: tuple[torch.Tensor, ...],
        grad_out: tuple[torch.Tensor, ...],
    ) -> None:
        self._gradients = grad_out[0].detach()

    def __call__(self, image_tensor: torch.Tensor, class_idx: int | None = None) -> GradCAMResult:
        """image_tensor: single preprocessed image, shape (1, C, H, W).

        Explicitly enables grad on the input (not just model params) — with
        a frozen backbone (all `features.*` params have requires_grad=False,
        per the transfer-learning setup in ml/cv/model.py), autograd won't
        build a graph through those layers at all unless the input itself
        requires grad, so the backward hook never fires without this. Caught
        during pipeline verification via an assertion failure, not assumed.
        """
        self.model.eval()
        image_tensor = image_tensor.clone().requires_grad_(True)
        output = self.model(image_tensor)
        probs = torch.softmax(output, dim=1)

        if class_idx is None:
            class_idx = int(torch.argmax(probs, dim=1).item())
        confidence = float(probs[0, class_idx].item())

        self.model.zero_grad()
        output[0, class_idx].backward()

        assert self._activations is not None
        assert self._gradients is not None

        weights = self._gradients.mean(dim=(2, 3), keepdim=True)  # global-average-pool gradients
        weighted = (weights * self._activations).sum(dim=1, keepdim=True)
        heatmap = F.relu(weighted).squeeze().numpy()

        if heatmap.max() > 0:
            heatmap = heatmap / heatmap.max()

        return GradCAMResult(heatmap=heatmap, predicted_class=class_idx, confidence=confidence)


def get_mobilenet_target_layer(model: nn.Module) -> nn.Module:
    """The last convolutional block of MobileNetV2's feature extractor —
    the standard Grad-CAM target for this architecture.

    Only valid for MobileNetV2-shaped models (has a `.features` Sequential) —
    `getattr` + cast rather than direct attribute access, since `model` is
    typed generically as `nn.Module` (the caller may pass any architecture
    in principle, even though this project only ever passes MobileNetV2).
    """
    features = cast(nn.Sequential, model.get_submodule("features"))
    target_layer: nn.Module = features[-1]
    return target_layer


def overlay_heatmap(image_rgb: np.ndarray, heatmap: np.ndarray, alpha: float = 0.4) -> np.ndarray:
    """Resize `heatmap` to match `image_rgb` and blend as a red-channel overlay.

    Avoids an OpenCV dependency for a one-line resize + colorize by using
    PIL, which is already a project dependency.
    """
    from PIL import Image

    h, w = image_rgb.shape[:2]
    heatmap_img = Image.fromarray((heatmap * 255).astype(np.uint8)).resize((w, h))
    heatmap_resized = np.asarray(heatmap_img).astype(np.float32) / 255.0

    overlay = image_rgb.copy().astype(np.float32)
    overlay[..., 0] = np.clip(overlay[..., 0] + alpha * heatmap_resized * 255, 0, 255)
    return overlay.astype(np.uint8)
