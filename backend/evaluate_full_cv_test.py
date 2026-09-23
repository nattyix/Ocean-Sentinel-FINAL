from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from ml.cv.dataset import build_dataloaders
from ml.cv.model import build_model
from ml.shared.registry import version_dir


BACKEND_DIR = Path(__file__).resolve().parent

DATASET_ROOT = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
)

MODEL_VERSION = "20260912-022449"


print("=" * 80)
print("FULL 9,600-IMAGE CV TEST EVALUATION")
print("=" * 80)
print()

print(f"Dataset root: {DATASET_ROOT}")
print(f"Model version: {MODEL_VERSION}")
print()


# ---------------------------------------------------------
# Build current dataloaders
# ---------------------------------------------------------

train_dir = DATASET_ROOT / "1. Training"
val_dir = DATASET_ROOT / "2. Validation"
test_dir = DATASET_ROOT / "3. Testing"

train_loader, val_loader, test_loader, class_names = build_dataloaders(
    (train_dir, val_dir, test_dir),
    batch_size=32,
)

print("Dataset sizes:")
print(f"  Training:   {len(train_loader.dataset)}")
print(f"  Validation: {len(val_loader.dataset)}")
print(f"  Testing:    {len(test_loader.dataset)}")
print()


# ---------------------------------------------------------
# Load exact champion architecture + weights
# ---------------------------------------------------------

device = torch.device("cpu")

model = build_model(
    n_classes=len(class_names),
    freeze_backbone=True,
    pretrained=False,
)

model_path = (
    version_dir("cv", MODEL_VERSION)
    / "mobilenet_v2.pt"
)

print(f"Loading model:")
print(model_path)
print()

state_dict = torch.load(
    model_path,
    map_location="cpu",
)

model.load_state_dict(state_dict)
model.to(device)
model.eval()


# ---------------------------------------------------------
# Evaluate full test set
# ---------------------------------------------------------

y_true = []
y_pred = []
y_proba = []

print("Running evaluation...")
print()

with torch.no_grad():

    total_batches = len(test_loader)

    for batch_idx, (images, labels) in enumerate(
        test_loader,
        start=1,
    ):

        images = images.to(device)

        outputs = model(images)

        probabilities = torch.softmax(
            outputs,
            dim=1,
        )

        predictions = torch.argmax(
            probabilities,
            dim=1,
        )

        y_true.extend(labels.tolist())
        y_pred.extend(
            predictions.cpu().tolist()
        )
        y_proba.extend(
            probabilities.cpu().tolist()
        )

        if batch_idx % 50 == 0 or batch_idx == total_batches:
            print(
                f"  Batch {batch_idx}/{total_batches}"
            )


y_true = np.array(y_true)
y_pred = np.array(y_pred)
y_proba = np.array(y_proba)


# ---------------------------------------------------------
# Metrics
# ---------------------------------------------------------

accuracy = accuracy_score(
    y_true,
    y_pred,
)

precision = precision_score(
    y_true,
    y_pred,
    average="macro",
    zero_division=0,
)

recall = recall_score(
    y_true,
    y_pred,
    average="macro",
    zero_division=0,
)

f1 = f1_score(
    y_true,
    y_pred,
    average="macro",
    zero_division=0,
)

roc_auc = roc_auc_score(
    y_true,
    y_proba,
    multi_class="ovr",
    average="macro",
)


print()
print("=" * 80)
print("OVERALL RESULTS")
print("=" * 80)
print()

print(f"Images evaluated: {len(y_true)}")
print(f"Accuracy:         {accuracy * 100:.2f}%")
print(f"Precision (macro): {precision * 100:.2f}%")
print(f"Recall (macro):    {recall * 100:.2f}%")
print(f"F1 (macro):        {f1 * 100:.2f}%")
print(f"ROC-AUC (macro):   {roc_auc * 100:.2f}%")
print()


# ---------------------------------------------------------
# Confusion matrix
# ---------------------------------------------------------

cm = confusion_matrix(
    y_true,
    y_pred,
)

print("=" * 80)
print("CONFUSION MATRIX")
print("=" * 80)
print()

print(
    "             Predicted"
)
print(
    "             B1    B2    B3    B4"
)

for i, row in enumerate(cm):

    print(
        f"True B{i + 1}     "
        f"{row[0]:4d}  "
        f"{row[1]:4d}  "
        f"{row[2]:4d}  "
        f"{row[3]:4d}"
    )

print()


# ---------------------------------------------------------
# Per-class accuracy
# ---------------------------------------------------------

print("=" * 80)
print("PER-CLASS RESULTS")
print("=" * 80)
print()

report = classification_report(
    y_true,
    y_pred,
    target_names=class_names,
    output_dict=True,
    zero_division=0,
)

for class_name in class_names:

    class_index = class_names.index(
        class_name
    )

    total = cm[class_index].sum()
    correct = cm[class_index, class_index]

    class_accuracy = (
        correct / total
        if total > 0
        else 0
    )

    print(
        f"{class_name:12s}: "
        f"{class_accuracy * 100:6.2f}% "
        f"({correct}/{total})"
    )

print()


# ---------------------------------------------------------
# Save predictions
# ---------------------------------------------------------

output_dir = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
)

output_dir.mkdir(
    parents=True,
    exist_ok=True,
)

output_path = (
    output_dir
    / "full_test_predictions.npz"
)

np.savez(
    output_path,
    y_true=y_true,
    y_pred=y_pred,
    y_proba=y_proba,
)

print("=" * 80)
print("PREDICTIONS SAVED")
print("=" * 80)
print()

print(output_path)
print()

print("=" * 80)
print("EVALUATION COMPLETE")
print("=" * 80)