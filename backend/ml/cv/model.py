"""Sea-state CV model: MobileNetV2 transfer learning.

Matches the model choice already used across the rest of the portfolio
(PoachWatch, the malaria project) and justified in the SDD §14 for
CPU-inference speed — kept consistent rather than introducing
EfficientNet/ResNet50/ViT, which the Sprint 3 brief lists as options but
the SDD already selected against for this exact CPU-only deployment
constraint.
"""

from __future__ import annotations

import logging
from typing import cast

import torch
from torch import nn
from torchvision import models


logger = logging.getLogger(__name__)


def build_model(
    n_classes: int,
    freeze_backbone: bool = True,
    pretrained: bool = True,
    fine_tune_layers: int = 0,
) -> nn.Module:
    """Build MobileNetV2 with optional partial backbone fine-tuning.

    Args:
        n_classes: Number of output classes.
        freeze_backbone: Whether to freeze the feature extractor.
        pretrained: Whether to use ImageNet pretrained weights.
        fine_tune_layers: Number of final MobileNetV2 feature blocks
            to leave trainable. 0 means the entire backbone is frozen.
    """
    weights = (
        models.MobileNet_V2_Weights.IMAGENET1K_V1
        if pretrained
        else None
    )

    model = models.mobilenet_v2(weights=weights)

    # Freeze the complete feature extractor first.
    for param in model.features.parameters():
        param.requires_grad = False

    # Optionally unfreeze the final feature blocks.
    if not freeze_backbone and fine_tune_layers > 0:
        total_blocks = len(model.features)
        start_index = max(0, total_blocks - fine_tune_layers)

        for block in model.features[start_index:]:
            for param in block.parameters():
                param.requires_grad = True

    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(
        in_features,
        n_classes,
    )

    return cast(nn.Module, model)


def train_one_epoch(
    model: nn.Module,
    loader: torch.utils.data.DataLoader[tuple[torch.Tensor, int]],
    optimizer: torch.optim.Optimizer,
    loss_fn: nn.Module,
    device: torch.device,
) -> float:
    model.train()
    total_loss = 0.0
    n_batches = 0
    total_batches = len(loader)

    for batch_idx, (images, labels) in enumerate(loader, start=1):
        images, labels = images.to(device), labels.to(device)

        optimizer.zero_grad()
        outputs = model(images)
        loss = loss_fn(outputs, labels)
        loss.backward()
        optimizer.step()

        total_loss += float(loss.item())
        n_batches += 1

        if batch_idx % 100 == 0 or batch_idx == total_batches:
            logger.info(
                "  Batch %d/%d (%.1f%%) loss=%.4f",
                batch_idx,
                total_batches,
                100 * batch_idx / total_batches,
                loss.item(),
            )

    return total_loss / max(n_batches, 1)


@torch.no_grad()
def evaluate(
    model: nn.Module,
    loader: torch.utils.data.DataLoader[tuple[torch.Tensor, int]],
    device: torch.device,
) -> tuple[list[int], list[int], list[list[float]]]:
    """Returns (y_true, y_pred, y_proba) for the full loader."""
    model.eval()
    y_true: list[int] = []
    y_pred: list[int] = []
    y_proba: list[list[float]] = []

    for images, labels in loader:
        images = images.to(device)
        outputs = model(images)
        probs = torch.softmax(outputs, dim=1)
        preds = torch.argmax(probs, dim=1)

        y_true.extend(labels.tolist())
        y_pred.extend(preds.cpu().tolist())
        y_proba.extend(probs.cpu().tolist())

    return y_true, y_pred, y_proba
