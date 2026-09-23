from pathlib import Path
from collections import defaultdict

import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent

TEST_DIR = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
    / "3. Testing"
)


def extract_source(filename):
    parts = filename.split("_")

    if len(parts) >= 2:
        return f"{parts[0]}_{parts[1]}"

    return filename


records = []

class_map = {
    "1": "beaufort_1",
    "2": "beaufort_2",
    "3": "beaufort_3",
    "4": "beaufort_4",
}


print("=" * 75)
print("TEST DATASET SOURCE DISTRIBUTION")
print("=" * 75)
print()

print(f"Test directory: {TEST_DIR}")
print()


for folder_name, class_name in class_map.items():

    class_dir = TEST_DIR / folder_name

    if not class_dir.exists():
        print(f"WARNING: missing {class_dir}")
        continue

    image_files = []

    for extension in [
        "*.jpg",
        "*.JPG",
        "*.jpeg",
        "*.JPEG",
        "*.png",
        "*.PNG",
    ]:
        image_files.extend(class_dir.glob(extension))

    for image_path in image_files:

        source = extract_source(image_path.name)

        records.append(
            {
                "source": source,
                "class": class_name,
                "filename": image_path.name,
            }
        )


df = pd.DataFrame(records)


print(f"Total test images found: {len(df)}")
print(f"Unique sources: {df['source'].nunique()}")
print()


# ---------------------------------------------------------
# Source x class distribution
# ---------------------------------------------------------

distribution = pd.crosstab(
    df["source"],
    df["class"],
)

for class_name in class_map.values():
    if class_name not in distribution.columns:
        distribution[class_name] = 0

distribution = distribution[
    [
        "beaufort_1",
        "beaufort_2",
        "beaufort_3",
        "beaufort_4",
    ]
]

distribution["TOTAL"] = distribution.sum(axis=1)

print("=" * 75)
print("SOURCE x CLASS DISTRIBUTION")
print("=" * 75)
print()

print(distribution.sort_values("TOTAL", ascending=False).to_string())
print()


# ---------------------------------------------------------
# Dominant class per source
# ---------------------------------------------------------

print("=" * 75)
print("DOMINANT CLASS PER SOURCE")
print("=" * 75)
print()

for source, row in distribution.iterrows():

    counts = row[
        [
            "beaufort_1",
            "beaufort_2",
            "beaufort_3",
            "beaufort_4",
        ]
    ]

    dominant_class = counts.idxmax()
    dominant_count = int(counts.max())
    total = int(row["TOTAL"])

    percentage = dominant_count / total * 100

    print(
        f"{source:12s} "
        f"dominant={dominant_class:12s} "
        f"{dominant_count:5d}/{total:5d} "
        f"({percentage:6.2f}%)"
    )


print()


# ---------------------------------------------------------
# Source-specific B2/B3 view
# ---------------------------------------------------------

print("=" * 75)
print("B2 / B3 SOURCES")
print("=" * 75)
print()

b23 = distribution[
    (distribution["beaufort_2"] > 0)
    | (distribution["beaufort_3"] > 0)
].copy()

print(
    b23[
        [
            "beaufort_2",
            "beaufort_3",
            "TOTAL",
        ]
    ].to_string()
)

print()


# ---------------------------------------------------------
# Save CSV for later analysis
# ---------------------------------------------------------

output_path = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "test_source_distribution.csv"
)

distribution.to_csv(output_path)

print("=" * 75)
print("ANALYSIS COMPLETE")
print("=" * 75)
print()
print(f"Saved distribution to:")
print(output_path)