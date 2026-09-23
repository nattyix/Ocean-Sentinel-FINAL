from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    confusion_matrix,
)

from ml.cv.dataset import build_dataloaders
from ml.cv.model import build_model
from ml.shared.registry import version_dir


MODEL_VERSION = "20260912-022449"

BACKEND_DIR = Path(__file__).resolve().parent

DATASET_ROOT = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
)

device = torch.device("cpu")


# ---------------------------------------------------------
# Dataset
# ---------------------------------------------------------

train_dir = DATASET_ROOT / "1. Training"
val_dir = DATASET_ROOT / "2. Validation"
test_dir = DATASET_ROOT / "3. Testing"

train_loader, val_loader, test_loader, class_names = build_dataloaders(
    (train_dir, val_dir, test_dir),
    batch_size=32,
)

print("=" * 80)
print("B2/B3 DECISION-BOUNDARY TUNING")
print("=" * 80)
print()
print(f"Model: {MODEL_VERSION}")
print(f"Validation images: {len(val_loader.dataset)}")
print(f"Test images:       {len(test_loader.dataset)}")
print()


# ---------------------------------------------------------
# Load champion
# ---------------------------------------------------------

model = build_model(
    n_classes=len(class_names),
    freeze_backbone=True,
    pretrained=False,
)

model_path = (
    version_dir("cv", MODEL_VERSION)
    / "mobilenet_v2.pt"
)

model.load_state_dict(
    torch.load(model_path, map_location="cpu")
)

model.to(device)
model.eval()


# ---------------------------------------------------------
# Collect probabilities
# ---------------------------------------------------------

def collect(loader):
    y_true = []
    y_proba = []

    with torch.no_grad():
        for images, labels in loader:
            outputs = model(images.to(device))
            probs = torch.softmax(outputs, dim=1)

            y_true.extend(labels.tolist())
            y_proba.extend(probs.cpu().tolist())

    return np.array(y_true), np.array(y_proba)


print("Collecting validation predictions...")
val_true, val_proba = collect(val_loader)

print("Collecting test predictions...")
test_true, test_proba = collect(test_loader)

print()


# ---------------------------------------------------------
# Normal argmax baseline
# ---------------------------------------------------------

def adjusted_predictions(proba, b3_bias):
    """
    Add a small logit-equivalent adjustment to B3.

    Positive values make B3 easier to select.
    Negative values make B3 harder to select.
    """

    scores = np.log(
        np.clip(proba, 1e-12, 1.0)
    )

    scores[:, 2] += b3_bias

    return np.argmax(scores, axis=1)


baseline_val_pred = adjusted_predictions(
    val_proba,
    0.0,
)

baseline_test_pred = adjusted_predictions(
    test_proba,
    0.0,
)

print("=" * 80)
print("BASELINE")
print("=" * 80)
print()

print(
    f"Validation accuracy: "
    f"{accuracy_score(val_true, baseline_val_pred) * 100:.2f}%"
)

print(
    f"Validation macro F1: "
    f"{f1_score(val_true, baseline_val_pred, average='macro') * 100:.2f}%"
)

print(
    f"Test accuracy: "
    f"{accuracy_score(test_true, baseline_test_pred) * 100:.2f}%"
)

print(
    f"Test macro F1: "
    f"{f1_score(test_true, baseline_test_pred, average='macro') * 100:.2f}%"
)

print()


# ---------------------------------------------------------
# Search B3 boundary adjustment using VALIDATION ONLY
# ---------------------------------------------------------

candidates = np.arange(
    -0.50,
    0.501,
    0.025,
)

results = []

for bias in candidates:

    pred = adjusted_predictions(
        val_proba,
        float(bias),
    )

    acc = accuracy_score(
        val_true,
        pred,
    )

    f1 = f1_score(
        val_true,
        pred,
        average="macro",
    )

    cm = confusion_matrix(
        val_true,
        pred,
        labels=[0, 1, 2, 3],
    )

    results.append(
        (
            float(bias),
            float(acc),
            float(f1),
            int(cm[1, 2]),  # B2 -> B3
            int(cm[2, 1]),  # B3 -> B2
        )
    )


# Sort by validation macro F1
results.sort(
    key=lambda x: x[2],
    reverse=True,
)

print("=" * 80)
print("TOP VALIDATION SETTINGS")
print("=" * 80)
print()

print(
    " Bias     Val Acc    Val F1    B2->B3    B3->B2"
)

for row in results[:10]:

    bias, acc, f1, b2b3, b3b2 = row

    print(
        f"{bias:+.3f}    "
        f"{acc * 100:7.2f}%   "
        f"{f1 * 100:7.2f}%   "
        f"{b2b3:7d}   "
        f"{b3b2:7d}"
    )

best_bias = results[0][0]

print()
print(
    f"Selected bias from validation: "
    f"{best_bias:+.3f}"
)
print()


# ---------------------------------------------------------
# Apply selected setting ONCE to test
# ---------------------------------------------------------

tuned_test_pred = adjusted_predictions(
    test_proba,
    best_bias,
)

test_acc = accuracy_score(
    test_true,
    tuned_test_pred,
)

test_f1 = f1_score(
    test_true,
    tuned_test_pred,
    average="macro",
)

test_cm = confusion_matrix(
    test_true,
    tuned_test_pred,
    labels=[0, 1, 2, 3],
)


print("=" * 80)
print("TUNED TEST RESULTS")
print("=" * 80)
print()

print(
    f"Test accuracy:   {test_acc * 100:.2f}%"
)

print(
    f"Test macro F1:   {test_f1 * 100:.2f}%"
)

print()

print(
    "             Predicted"
)

print(
    "             B1    B2    B3    B4"
)

for i, row in enumerate(test_cm):

    print(
        f"True B{i + 1}     "
        f"{row[0]:4d}  "
        f"{row[1]:4d}  "
        f"{row[2]:4d}  "
        f"{row[3]:4d}"
    )

print()


# ---------------------------------------------------------
# Save tuning result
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
    / "b23_boundary_tuning.npz"
)

np.savez(
    output_path,
    best_bias=best_bias,
    validation_results=np.array(results),
    test_true=test_true,
    test_pred=tuned_test_pred,
)

print("=" * 80)
print("SAVED")
print("=" * 80)
print()
print(output_path)