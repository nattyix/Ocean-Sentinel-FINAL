from pathlib import Path
import time

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset
from ml.cv.dataset import build_dataloaders
from ml.cv.model import build_model, train_one_epoch, evaluate


ROOT = Path(
    r"C:\Users\Limnisha Changkakati\OneDrive\Desktop"
    r"\Ocean-FYP-NEW\Ocean-FYP-main"
    r"\datasets\raw\images\224x224\224x224"
)

train_loader, val_loader, test_loader, classes = build_dataloaders(
    (
        ROOT / "1. Training",
        ROOT / "2. Validation",
        ROOT / "3. Testing",
    ),
    batch_size=32,
    num_workers=0,
)

# Use only 100 images per class for the smoke test.
# This is NOT our final training dataset.
def balanced_subset(loader, samples_per_class=100):
    dataset = loader.dataset
    selected = []
    counts = {i: 0 for i in range(len(classes))}

    for index in range(len(dataset)):
        _, label = dataset[index]

        if counts[label] < samples_per_class:
            selected.append(index)
            counts[label] += 1

        if all(count == samples_per_class for count in counts.values()):
            break

    return DataLoader(
        Subset(dataset, selected),
        batch_size=32,
        shuffle=True,
        num_workers=0,
    )


small_train = balanced_subset(train_loader, 100)

device = torch.device("cpu")

model = build_model(
    n_classes=len(classes),
    freeze_backbone=True,
    pretrained=True,
).to(device)

optimizer = torch.optim.Adam(
    model.classifier.parameters(),
    lr=1e-3,
)

loss_fn = nn.CrossEntropyLoss()

print("Classes:", classes)
print("Smoke-test training images:", len(small_train.dataset))
print("Smoke-test batches:", len(small_train))
print("Starting tiny training run...")

start = time.time()

train_loss = train_one_epoch(
    model,
    small_train,
    optimizer,
    loss_fn,
    device,
)

elapsed = time.time() - start

print(f"Training loss: {train_loss:.4f}")
print(f"Training time: {elapsed:.1f} seconds")
print("Tiny training run complete.")

# Test evaluation on only 400 test images.
small_test = balanced_subset(test_loader, 100)

y_true, y_pred, _ = evaluate(
    model,
    small_test,
    device,
)

accuracy = sum(
    true == pred
    for true, pred in zip(y_true, y_pred)
) / len(y_true)

print(f"Smoke-test accuracy: {accuracy:.4f}")
print("SMOKE TEST SUCCESS")