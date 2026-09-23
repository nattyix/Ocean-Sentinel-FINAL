from pathlib import Path
import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent

DATASET_ROOT = (
    BACKEND_DIR.parent
    / "datasets"
    / "raw"
    / "images"
    / "224x224"
    / "224x224"
)

SPLITS = {
    "Training": "1. Training",
    "Validation": "2. Validation",
    "Testing": "3. Testing",
}

CLASSES = {
    "1": "beaufort_1",
    "2": "beaufort_2",
    "3": "beaufort_3",
    "4": "beaufort_4",
}


def extract_source(filename):
    parts = filename.split("_")

    if len(parts) >= 2:
        return f"{parts[0]}_{parts[1]}"

    return filename


records = []


print("=" * 80)
print("COMPLETE DATASET SOURCE / SPLIT ANALYSIS")
print("=" * 80)
print()

print(f"Dataset root:")
print(DATASET_ROOT)
print()


# =========================================================
# Scan every split
# =========================================================

for split_label, split_folder in SPLITS.items():

    split_dir = DATASET_ROOT / split_folder

    print("-" * 80)
    print(f"{split_label.upper()}")
    print("-" * 80)

    if not split_dir.exists():
        print(f"WARNING: directory does not exist: {split_dir}")
        print()
        continue

    split_total = 0

    for class_number, class_name in CLASSES.items():

        class_dir = split_dir / class_number

        if not class_dir.exists():
            print(
                f"WARNING: missing class directory: {class_dir}"
            )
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

        count = len(image_files)
        split_total += count

        print(
            f"{class_name:12s}: {count:5d} images"
        )

        for image_path in image_files:

            source = extract_source(image_path.name)

            records.append(
                {
                    "split": split_label,
                    "class": class_name,
                    "source": source,
                    "filename": image_path.name,
                }
            )

    print(
        f"TOTAL {split_label.upper():10s}: {split_total:5d}"
    )
    print()


df = pd.DataFrame(records)


# =========================================================
# Overall counts
# =========================================================

print("=" * 80)
print("OVERALL COUNTS")
print("=" * 80)
print()

print(
    df.groupby(["split", "class"])
    .size()
    .unstack(fill_value=0)
    .to_string()
)

print()

print(
    "Total images scanned:",
    len(df)
)

print()


# =========================================================
# Source counts by split
# =========================================================

print("=" * 80)
print("UNIQUE SOURCES BY SPLIT")
print("=" * 80)
print()

for split in SPLITS:

    sources = sorted(
        df.loc[df["split"] == split, "source"]
        .unique()
    )

    print(
        f"{split:12s}: {len(sources):3d} unique sources"
    )

    print(
        "  ",
        ", ".join(sources)
    )

    print()


# =========================================================
# Source x split
# =========================================================

print("=" * 80)
print("SOURCE x SPLIT")
print("=" * 80)
print()

source_split = pd.crosstab(
    df["source"],
    df["split"],
)

print(source_split.to_string())
print()


# =========================================================
# Source x class
# =========================================================

print("=" * 80)
print("SOURCE x CLASS")
print("=" * 80)
print()

source_class = pd.crosstab(
    df["source"],
    df["class"],
)

print(source_class.to_string())
print()


# =========================================================
# Source overlap
# =========================================================

print("=" * 80)
print("SOURCE OVERLAP BETWEEN SPLITS")
print("=" * 80)
print()

split_sources = {}

for split in SPLITS:

    split_sources[split] = set(
        df.loc[df["split"] == split, "source"]
    )


pairs = [
    ("Training", "Validation"),
    ("Training", "Testing"),
    ("Validation", "Testing"),
]

for a, b in pairs:

    overlap = sorted(
        split_sources[a] & split_sources[b]
    )

    print(
        f"{a} ∩ {b}: "
        f"{len(overlap)} overlapping sources"
    )

    if overlap:
        print(
            "  ",
            ", ".join(overlap)
        )

    print()


# =========================================================
# Sources shared by ALL splits
# =========================================================

shared_all = (
    split_sources["Training"]
    & split_sources["Validation"]
    & split_sources["Testing"]
)

print("=" * 80)
print("SOURCES SHARED BY ALL THREE SPLITS")
print("=" * 80)
print()

print(
    f"Count: {len(shared_all)}"
)

if shared_all:
    print(
        ", ".join(sorted(shared_all))
    )

print()


# =========================================================
# Class purity of each source
# =========================================================

print("=" * 80)
print("SOURCE CLASS PURITY")
print("=" * 80)
print()

for source in sorted(df["source"].unique()):

    counts = (
        df.loc[df["source"] == source, "class"]
        .value_counts()
    )

    total = counts.sum()

    dominant_class = counts.idxmax()
    dominant_count = counts.max()

    purity = dominant_count / total * 100

    print(
        f"{source:12s} "
        f"dominant={dominant_class:12s} "
        f"{dominant_count:5d}/{total:5d} "
        f"purity={purity:6.2f}%"
    )

print()


# =========================================================
# Save full CSV
# =========================================================

output_path = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "all_split_source_analysis.csv"
)

df.to_csv(
    output_path,
    index=False
)

print("=" * 80)
print("ANALYSIS COMPLETE")
print("=" * 80)
print()

print(
    f"Saved detailed CSV to:"
)
print(output_path)