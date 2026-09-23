from pathlib import Path

from datasets import load_dataset, Value
from PIL import Image


# ---------------------------------------------------------
# Ocean Sentinel — External OOD image collection
# Source: Places365 / OpenOOD-derived dataset
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / ".." / "datasets" / "raw" / "ood_source"

DATASET_ID = "torch-uncertainty/Places365"
SPLIT = "train"

TARGET_IMAGES = 100

OUTPUT.mkdir(parents=True, exist_ok=True)

print("Loading Places365 in streaming mode...")

dataset = load_dataset(
    DATASET_ID,
    split=SPLIT,
    streaming=True,
)

# The repository's label metadata is malformed for the current
# datasets version. We do not need labels for OOD detection,
# so treat the label as an ordinary string instead of ClassLabel.
dataset = dataset.cast_column("label", Value("string"))

print("Dataset loaded.")
print("Collecting", TARGET_IMAGES, "external OOD images...")

saved = 0

for index, item in enumerate(dataset):

    if saved >= TARGET_IMAGES:
        break

    try:
        image = item["image"]

        if image is None:
            continue

        image = image.convert("RGB")

        # Skip images that are too small for our 224x224 pipeline.
        if min(image.size) < 224:
            continue

        filename = OUTPUT / f"places365_{saved:04d}.jpg"

        image.save(
            filename,
            quality=95
        )

        saved += 1

        print(
            f"[{saved:03d}/{TARGET_IMAGES}] "
            f"saved {filename.name} "
            f"size={image.size}"
        )

    except Exception as exc:
        print(f"Skipping image {index}: {exc}")


print()
print("=" * 60)
print("OOD DOWNLOAD COMPLETE")
print("=" * 60)
print(f"Images saved: {saved}")
print(f"Location: {OUTPUT.resolve()}")