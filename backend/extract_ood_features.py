from pathlib import Path

import numpy as np
import torch
from PIL import Image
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


print("Loading CV model...")
bundle = load_cv_bundle()

model = bundle.model
model.eval()

device = torch.device("cpu")
model.to(device)

print("Model loaded.")
print("Model version:", bundle.metadata.version)


def get_image_paths(directory: Path):
    extensions = {".jpg", ".jpeg", ".JPG", ".JPEG", ".png", ".PNG"}

    paths = [
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix in extensions
    ]

    return sorted(paths)


def extract_features(image_paths):
    features = []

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

        features.append(feature_vector.squeeze(0).cpu().numpy())

        if index % 100 == 0 or index == total:
            print(f"  processed {index}/{total}")

    return np.asarray(features, dtype=np.float32)


print()
print("=" * 70)
print("Feature Extraction")
print("=" * 70)

val_images = get_image_paths(VAL_DIR)
test_images = get_image_paths(TEST_DIR)
ood_images = get_image_paths(OOD_DIR)

print(f"MU-SSiD validation images: {len(val_images)}")
print(f"MU-SSiD test images:       {len(test_images)}")
print(f"OOD images:                {len(ood_images)}")


print()
print("Extracting MU-SSiD validation features...")
val_features = extract_features(val_images)

print()
print("MU-SSiD validation feature matrix:", val_features.shape)


print()
print("Extracting MU-SSiD test features...")
test_features = extract_features(test_images)

print()
print("MU-SSiD test feature matrix:", test_features.shape)


print()
print("Extracting OOD features...")
ood_features = extract_features(ood_images)

print()
print("OOD feature matrix:", ood_features.shape)


np.save(
    OUTPUT_DIR / "in_domain_val_features.npy",
    val_features,
)

np.save(
    OUTPUT_DIR / "in_domain_test_features.npy",
    test_features,
)

np.save(
    OUTPUT_DIR / "ood_features.npy",
    ood_features,
)


print()
print("=" * 70)
print("FEATURE EXTRACTION COMPLETE")
print("=" * 70)

print(
    "Validation features:",
    OUTPUT_DIR / "in_domain_val_features.npy",
)

print(
    "Test features:",
    OUTPUT_DIR / "in_domain_test_features.npy",
)

print(
    "OOD features:",
    OUTPUT_DIR / "ood_features.npy",
)