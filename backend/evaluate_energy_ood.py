from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.metrics import roc_auc_score, roc_curve
from torchvision import transforms

from app.services.inference.model_loader import load_cv_bundle


ROOT = Path(__file__).resolve().parent

VAL_DIR = ROOT / "../datasets/raw/images/224x224/224x224/2. Validation"
TEST_DIR = ROOT / "../datasets/raw/images/224x224/224x224/3. Testing"
OOD_DIR = ROOT / "../datasets/raw/ood_source"

OUTPUT_DIR = ROOT / "models/artifacts/cv/ood"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_SIZE = 224

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

TRANSFORM = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ]
)


print("=" * 70)
print("ENERGY-BASED OOD EVALUATION")
print("=" * 70)


# ---------------------------------------------------------------------
# Load the actual trained CV model
# ---------------------------------------------------------------------

print()
print("Loading CV model...")

bundle = load_cv_bundle()

model = bundle.model
model.eval()

device = torch.device("cpu")
model.to(device)

print("Model version:", bundle.metadata.version)


# ---------------------------------------------------------------------
# Collect image paths
# ---------------------------------------------------------------------

def get_image_paths(directory):
    extensions = {".jpg", ".jpeg", ".JPG", ".JPEG", ".png", ".PNG"}

    paths = [
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix in extensions
    ]

    return sorted(paths)


val_images = get_image_paths(VAL_DIR)
test_images = get_image_paths(TEST_DIR)
ood_images = get_image_paths(OOD_DIR)

print()
print("Validation images:", len(val_images))
print("Test images:      ", len(test_images))
print("OOD images:       ", len(ood_images))


# ---------------------------------------------------------------------
# Extract logits
#
# We use the actual classifier output before softmax.
# ---------------------------------------------------------------------

def extract_logits(image_paths):
    logits_list = []

    total = len(image_paths)

    for index, image_path in enumerate(image_paths, start=1):
        image = Image.open(image_path).convert("RGB")

        tensor = TRANSFORM(image).unsqueeze(0).to(device)

        with torch.no_grad():
            feature_map = model.features(tensor)

            feature_vector = torch.nn.functional.adaptive_avg_pool2d(
                feature_map,
                (1, 1),
            ).flatten(1)

            logits = model.classifier(feature_vector)

        logits_list.append(
            logits.squeeze(0).cpu().numpy()
        )

        if index % 100 == 0 or index == total:
            print(f"  processed {index}/{total}")

    return np.asarray(logits_list, dtype=np.float32)


# ---------------------------------------------------------------------
# Energy score
#
# E(x) = -T * logsumexp(logits / T)
#
# Lower energy = more confident / more in-domain-like.
# Therefore we negate the energy so that:
#
#     HIGHER OOD SCORE = more OOD-like
#
# This makes AUROC interpretation consistent with our previous tests.
# ---------------------------------------------------------------------

def calculate_energy(logits, temperature):
    logits_tensor = torch.from_numpy(logits)

    energy = -temperature * torch.logsumexp(
        logits_tensor / temperature,
        dim=1,
    )

    return energy.numpy()


print()
print("=" * 70)
print("Extracting validation logits")
print("=" * 70)

val_logits = extract_logits(val_images)

print()
print("Validation logits:", val_logits.shape)


print()
print("=" * 70)
print("Extracting test logits")
print("=" * 70)

test_logits = extract_logits(test_images)

print()
print("Test logits:", test_logits.shape)


print()
print("=" * 70)
print("Extracting OOD logits")
print("=" * 70)

ood_logits = extract_logits(ood_images)

print()
print("OOD logits:", ood_logits.shape)


# ---------------------------------------------------------------------
# Evaluate several temperatures
#
# We don't assume that the calibration temperature used for confidence
# calibration is automatically optimal for OOD detection.
#
# We test several standard temperatures and let the validation/test
# results show us what works.
# ---------------------------------------------------------------------

temperatures = [
    0.5,
    1.0,
    2.0,
    2.78,
    4.0,
    8.0,
]


def evaluate_temperature(temperature):
    val_energy = calculate_energy(
        val_logits,
        temperature,
    )

    test_energy = calculate_energy(
        test_logits,
        temperature,
    )

    ood_energy = calculate_energy(
        ood_logits,
        temperature,
    )

    # Negate because lower energy is generally more ID-like.
    val_scores = -val_energy
    test_scores = -test_energy
    ood_scores = -ood_energy

    y_true = np.concatenate(
        [
            np.zeros(len(test_scores), dtype=np.int32),
            np.ones(len(ood_scores), dtype=np.int32),
        ]
    )

    y_scores = np.concatenate(
        [
            test_scores,
            ood_scores,
        ]
    )

    auroc = roc_auc_score(
        y_true,
        y_scores,
    )

    fpr, tpr, thresholds = roc_curve(
        y_true,
        y_scores,
    )

    valid_indices = np.where(tpr >= 0.95)[0]

    if len(valid_indices) > 0:
        index = valid_indices[0]
        fpr95 = fpr[index]
    else:
        fpr95 = 1.0

    # Validation-derived thresholds.
    threshold_95 = np.percentile(
        val_scores,
        95,
    )

    threshold_99 = np.percentile(
        val_scores,
        99,
    )

    test_fpr_95 = np.mean(
        test_scores >= threshold_95
    )

    ood_tpr_95 = np.mean(
        ood_scores >= threshold_95
    )

    test_fpr_99 = np.mean(
        test_scores >= threshold_99
    )

    ood_tpr_99 = np.mean(
        ood_scores >= threshold_99
    )

    return {
        "temperature": temperature,
        "auroc": auroc,
        "fpr95": fpr95,
        "val_mean": val_scores.mean(),
        "test_mean": test_scores.mean(),
        "ood_mean": ood_scores.mean(),
        "threshold_95": threshold_95,
        "threshold_99": threshold_99,
        "test_fpr_95": test_fpr_95,
        "ood_tpr_95": ood_tpr_95,
        "test_fpr_99": test_fpr_99,
        "ood_tpr_99": ood_tpr_99,
    }


print()
print("=" * 70)
print("ENERGY SCORE RESULTS")
print("=" * 70)

results = []

for temperature in temperatures:
    result = evaluate_temperature(
        temperature
    )

    results.append(result)

    print()
    print(f"Temperature: {temperature}")
    print("-" * 70)

    print(
        f"AUROC: {result['auroc']:.4f} "
        f"({result['auroc'] * 100:.2f}%)"
    )

    print(
        f"FPR95: {result['fpr95']:.4f} "
        f"({result['fpr95'] * 100:.2f}%)"
    )

    print(
        f"Test mean score: {result['test_mean']:.4f}"
    )

    print(
        f"OOD mean score:  {result['ood_mean']:.4f}"
    )

    print(
        f"95th threshold: {result['threshold_95']:.4f}"
    )

    print(
        f"Test false-OOD @95th: "
        f"{result['test_fpr_95']:.4f} "
        f"({result['test_fpr_95'] * 100:.2f}%)"
    )

    print(
        f"OOD detection @95th: "
        f"{result['ood_tpr_95']:.4f} "
        f"({result['ood_tpr_95'] * 100:.2f}%)"
    )

    print(
        f"99th threshold: {result['threshold_99']:.4f}"
    )

    print(
        f"Test false-OOD @99th: "
        f"{result['test_fpr_99']:.4f} "
        f"({result['test_fpr_99'] * 100:.2f}%)"
    )

    print(
        f"OOD detection @99th: "
        f"{result['ood_tpr_99']:.4f} "
        f"({result['ood_tpr_99'] * 100:.2f}%)"
    )


# ---------------------------------------------------------------------
# Find best AUROC temperature
# ---------------------------------------------------------------------

best_result = max(
    results,
    key=lambda result: result["auroc"],
)


print()
print("=" * 70)
print("BEST ENERGY CONFIGURATION")
print("=" * 70)

print(
    f"Temperature: {best_result['temperature']}"
)

print(
    f"AUROC: {best_result['auroc']:.4f} "
    f"({best_result['auroc'] * 100:.2f}%)"
)

print(
    f"FPR95: {best_result['fpr95']:.4f} "
    f"({best_result['fpr95'] * 100:.2f}%)"
)


# ---------------------------------------------------------------------
# Save results
# ---------------------------------------------------------------------

results_file = OUTPUT_DIR / "energy_ood_results.txt"

with results_file.open("w", encoding="utf-8") as file:
    file.write(
        "Ocean Sentinel - Energy-Based OOD Evaluation\n"
    )
    file.write("=" * 60 + "\n\n")

    file.write(
        f"Validation images: {len(val_images)}\n"
    )

    file.write(
        f"Test images: {len(test_images)}\n"
    )

    file.write(
        f"OOD images: {len(ood_images)}\n\n"
    )

    for result in results:
        file.write(
            f"Temperature: {result['temperature']}\n"
        )

        file.write(
            f"AUROC: {result['auroc']:.6f}\n"
        )

        file.write(
            f"FPR95: {result['fpr95']:.6f}\n"
        )

        file.write(
            f"Test FPR @95th: {result['test_fpr_95']:.6f}\n"
        )

        file.write(
            f"OOD TPR @95th: {result['ood_tpr_95']:.6f}\n"
        )

        file.write(
            f"Test FPR @99th: {result['test_fpr_99']:.6f}\n"
        )

        file.write(
            f"OOD TPR @99th: {result['ood_tpr_99']:.6f}\n\n"
        )

    file.write(
        "BEST CONFIGURATION\n"
    )

    file.write(
        f"Temperature: {best_result['temperature']}\n"
    )

    file.write(
        f"AUROC: {best_result['auroc']:.6f}\n"
    )

    file.write(
        f"FPR95: {best_result['fpr95']:.6f}\n"
    )


print()
print("=" * 70)
print("Evaluation saved to:")
print(results_file)
print("=" * 70)