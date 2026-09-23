"""Computer Vision Engine â€” training pipeline.

Trains MobileNetV2 (transfer learning, frozen backbone + fine-tuned
classifier head) on the real MU-SSiD sea-state dataset.

The pipeline:
- trains with configurable epochs and batch size
- reports batch-level progress
- tracks validation accuracy
- keeps the best validation checkpoint
- evaluates the best checkpoint on the untouched test set
- generates Grad-CAM samples
- saves versioned artifacts through the model registry

Run with:
    python -m ml.cv.train
"""

from __future__ import annotations

import logging
import time
from collections.abc import Sized
from pathlib import Path
from typing import cast

import numpy as np
import torch
from sklearn.metrics import (
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from torch import nn

class OrdinalCrossEntropyLoss(nn.Module):
    """Cross-entropy with an additional penalty for ordinal class distance.

    Beaufort classes are ordered:
        B1 < B2 < B3 < B4

    The additional term discourages predictions that are farther away
    from the true sea-state class.
    """

    def __init__(self, ordinal_weight: float = 0.15) -> None:
        super().__init__()
        self.ordinal_weight = ordinal_weight
        self.cross_entropy = nn.CrossEntropyLoss()

    def forward(
        self,
        logits: torch.Tensor,
        targets: torch.Tensor,
    ) -> torch.Tensor:
        ce_loss = self.cross_entropy(logits, targets)

        probabilities = torch.softmax(logits, dim=1)

        class_indices = torch.arange(
            logits.size(1),
            device=logits.device,
            dtype=probabilities.dtype,
        )

        expected_class = (
            probabilities * class_indices.unsqueeze(0)
        ).sum(dim=1)

        target_class = targets.to(probabilities.dtype)

        ordinal_loss = torch.mean(
            (expected_class - target_class) ** 2
        )

        return ce_loss + self.ordinal_weight * ordinal_loss

from ml.cv.dataset import build_dataloaders, denormalize
from ml.cv.gradcam import GradCAM, get_mobilenet_target_layer, overlay_heatmap
from ml.cv.model import build_model, evaluate, train_one_epoch
from ml.shared.registry import (
    ModelMetadata,
    new_version,
    save_metadata,
    save_training_report,
    set_latest,
    version_dir,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("ml.cv.train")

ENGINE_NAME = "cv"
SEED = 42
N_GRADCAM_SAMPLES = 6


def _resolve_split_dirs(dataset_root: Path) -> tuple[Path, Path, Path]:
    """Find train/validation/test folders regardless of exact naming."""

    candidates = {
        p.name.lower(): p
        for p in dataset_root.iterdir()
        if p.is_dir()
    }

    def find(*keywords: str) -> Path:
        for name, path in candidates.items():
            if any(kw in name for kw in keywords):
                return path

        raise FileNotFoundError(
            f"Could not find a folder matching {keywords} "
            f"under {dataset_root}. Found: {list(candidates.keys())}"
        )

    return find("train"), find("valid"), find("test")


def train(
    dataset_root: Path | None = None,
    epochs: int = 5,
    batch_size: int = 32,
    pretrained: bool = True,
    ordinal_weight: float = 0.15,

) -> str:

    torch.manual_seed(SEED)

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    logger.info("Using device: %s", device)

    dataset_root = dataset_root or (
        Path(__file__).resolve().parent.parent.parent.parent
        / "datasets"
        / "raw"
        / "images"
        / "224x224"
        / "224x224"
    )

    train_dir, val_dir, test_dir = _resolve_split_dirs(dataset_root)

    logger.info("train=%s", train_dir)
    logger.info("val=%s", val_dir)
    logger.info("test=%s", test_dir)

    train_loader, val_loader, test_loader, class_names = build_dataloaders(
        (train_dir, val_dir, test_dir),
        batch_size=batch_size,
    )

    n_classes = len(class_names)

    logger.info("Classes: %s", class_names)
    logger.info(
        "Dataset sizes: train=%d val=%d test=%d",
        len(cast(Sized, train_loader.dataset)),
        len(cast(Sized, val_loader.dataset)),
        len(cast(Sized, test_loader.dataset)),
    )

    model = build_model(
        n_classes=len(class_names),
        freeze_backbone=False,
        pretrained=pretrained,
        fine_tune_layers=3,
    ).to(device)

    classifier_head = cast(nn.Module, model.classifier)

    optimizer = torch.optim.Adam(
        filter(lambda p: p.requires_grad, model.parameters()),
        lr=1e-4,
    )

    loss_fn = OrdinalCrossEntropyLoss(
        ordinal_weight=ordinal_weight,
    )

    train_loss_history: list[float] = []
    val_accuracy_history: list[float] = []
    epoch_times: list[float] = []

    best_val_accuracy = -1.0
    best_state_dict = None

    logger.info(
        "Starting training: epochs=%d batch_size=%d",
        epochs,
        batch_size,
    )

    for epoch in range(epochs):

        epoch_start = time.perf_counter()

        logger.info(
            "========== Epoch %d/%d ==========",
            epoch + 1,
            epochs,
        )

        train_loss = train_one_epoch(
            model,
            train_loader,
            optimizer,
            loss_fn,
            device,
        )

        train_loss_history.append(train_loss)

        y_true, y_pred, _ = evaluate(
            model,
            val_loader,
            device,
        )

        val_acc = (
            float(
                np.mean(
                    np.array(y_true) == np.array(y_pred)
                )
            )
            if y_true
            else 0.0
        )

        val_accuracy_history.append(val_acc)

        epoch_time = time.perf_counter() - epoch_start
        epoch_times.append(epoch_time)

        logger.info(
            "Epoch %d/%d complete: "
            "train_loss=%.4f val_acc=%.4f time=%.1fs",
            epoch + 1,
            epochs,
            train_loss,
            val_acc,
            epoch_time,
        )

        if val_acc > best_val_accuracy:
            best_val_accuracy = val_acc

            best_state_dict = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }

            logger.info(
                "New best model: validation accuracy=%.4f",
                best_val_accuracy,
            )

    if best_state_dict is None:
        raise RuntimeError("Training completed without producing a model.")

    model.load_state_dict(best_state_dict)
    model.to(device)

    logger.info(
        "Best validation accuracy: %.4f",
        best_val_accuracy,
    )

    # ---------------------------------------------------------
    # Test-set evaluation
    # ---------------------------------------------------------

    logger.info("Evaluating best model on test set...")

    y_true, y_pred, y_proba = evaluate(
        model,
        test_loader,
        device,
    )

    y_true_arr = np.array(y_true)
    y_pred_arr = np.array(y_pred)
    y_proba_arr = np.array(y_proba)

    accuracy = (
        float(np.mean(y_true_arr == y_pred_arr))
        if len(y_true)
        else 0.0
    )

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true_arr,
        y_pred_arr,
        average="macro",
        zero_division=0,
    )

    cm = confusion_matrix(
        y_true_arr,
        y_pred_arr,
        labels=list(range(n_classes)),
    ).tolist()

    roc_auc: float | None = None

    if len(np.unique(y_true_arr)) > 1:
        try:
            roc_auc = float(
                roc_auc_score(
                    y_true_arr,
                    y_proba_arr,
                    multi_class="ovr",
                    average="macro",
                )
            )
        except ValueError:
            roc_auc = None

    logger.info(
        "Test results:"
        " accuracy=%.4f"
        " precision=%.4f"
        " recall=%.4f"
        " f1=%.4f"
        " roc_auc=%s",
        accuracy,
        precision,
        recall,
        f1,
        roc_auc,
    )

    # ---------------------------------------------------------
    # Save model version
    # ---------------------------------------------------------

    version = new_version()

    target_dir = version_dir(
        ENGINE_NAME,
        version,
    )

    target_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    torch.save(
        model.state_dict(),
        target_dir / "mobilenet_v2.pt",
    )

    # ---------------------------------------------------------
    # Grad-CAM samples
    # ---------------------------------------------------------

    gradcam_dir = target_dir / "gradcam_samples"

    gradcam_dir.mkdir(
        exist_ok=True,
    )

    cam = GradCAM(
        model,
        get_mobilenet_target_layer(model),
    )

    saved_samples = 0

    for images, labels in test_loader:

        for i in range(images.size(0)):

            if saved_samples >= N_GRADCAM_SAMPLES:
                break

            single = images[i : i + 1].to(device)

            result = cam(single)

            rgb = (
                denormalize(images[i])
                .permute(1, 2, 0)
                .numpy()
                * 255
            ).astype(np.uint8)

            overlay = overlay_heatmap(
                rgb,
                result.heatmap,
            )

            from PIL import Image

            Image.fromarray(overlay).save(
                gradcam_dir
                / (
                    f"sample_{saved_samples}"
                    f"_true{labels[i].item()}"
                    f"_pred{result.predicted_class}.png"
                )
            )

            saved_samples += 1

        if saved_samples >= N_GRADCAM_SAMPLES:
            break

    logger.info(
        "Saved %d Grad-CAM samples to %s",
        saved_samples,
        gradcam_dir,
    )

    # ---------------------------------------------------------
    # Metadata
    # ---------------------------------------------------------

    dataset_size = {
        "train": len(
            cast(Sized, train_loader.dataset)
        ),
        "val": len(
            cast(Sized, val_loader.dataset)
        ),
        "test": len(
            cast(Sized, test_loader.dataset)
        ),
    }

    is_preliminary = dataset_size["train"] < 500

    metadata = ModelMetadata(
        engine=ENGINE_NAME,
        version=version,
        framework="torch",
        model_class="mobilenet_v2",
        trained_at=version,
        feature_names=["image"],
        hyperparameters={
            "epochs": epochs,
            "batch_size": batch_size,
            "lr": 1e-4,
            "ordinal_weight": ordinal_weight,
            "ordinal_loss": True,
            "frozen_backbone": False,
            "fine_tune_layers": 3,
            "best_validation_accuracy": best_val_accuracy,
        },
        random_seed=SEED,
        dataset_summary=dataset_size,
        is_preliminary=is_preliminary,
        preliminary_note=(
            f"Trained on only {dataset_size['train']} images â€” "
            "treat as a pipeline smoke test, not a "
            "production-quality classifier."
            if is_preliminary
            else ""
        ),
        extra={
            "class_names": class_names,
        },
    )

    save_metadata(
        ENGINE_NAME,
        version,
        metadata,
    )

    # ---------------------------------------------------------
    # Training report
    # ---------------------------------------------------------

    report = {
        "engine": ENGINE_NAME,
        "version": version,
        "train_loss_curve": train_loss_history,
        "val_accuracy_curve": val_accuracy_history,
        "epoch_times_seconds": epoch_times,
        "best_validation_accuracy": best_val_accuracy,
        "test_metrics": {
            "accuracy": accuracy,
            "precision_macro": float(precision),
            "recall_macro": float(recall),
            "f1_macro": float(f1),
            "roc_auc_macro": roc_auc,
        },
        "confusion_matrix": cm,
        "class_names": class_names,
        "gradcam_sample_count": saved_samples,
        "is_preliminary": is_preliminary,
    }

    save_training_report(
        ENGINE_NAME,
        version,
        report,
    )

    if not is_preliminary:
        set_latest(
            ENGINE_NAME,
            version,
        )

        logger.info(
            "Saved version %s and set it as latest.",
            version,
        )
    else:
        logger.info(
            "Saved preliminary version %s; deployment pointer unchanged.",
            version,
        )

    return version


if __name__ == "__main__":
    train(ordinal_weight=0.15)
