from pathlib import Path

import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent

CSV_PATH = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "misclassified_images.csv"
)

df = pd.read_csv(CSV_PATH)


def extract_source(image_path):
    """
    Extract the first filename component.

    Example:
    DSC_1390_FA_11700_224x224.JPG
    -> DSC_1390
    """
    name = Path(str(image_path)).name
    parts = name.split("_")

    if len(parts) >= 2:
        return f"{parts[0]}_{parts[1]}"

    return name


df["source"] = df["image_path"].apply(extract_source)


print("=" * 75)
print("CV SOURCE / SEQUENCE BIAS ANALYSIS")
print("=" * 75)
print()

print(f"Total misclassified images: {len(df)}")
print(f"Unique sources among errors: {df['source'].nunique()}")
print()


# ---------------------------------------------------------
# B3 -> B2
# ---------------------------------------------------------

b3_b2 = df[
    (df["true_class"] == "beaufort_3")
    & (df["predicted_class"] == "beaufort_2")
].copy()

print("=" * 75)
print("B3 -> B2 ERRORS BY SOURCE")
print("=" * 75)
print()

b3_counts = (
    b3_b2["source"]
    .value_counts()
    .reset_index()
)

b3_counts.columns = ["source", "errors"]

b3_counts["percentage"] = (
    b3_counts["errors"] / len(b3_b2) * 100
)

print(b3_counts.head(20).to_string(index=False))
print()


# ---------------------------------------------------------
# B2 -> B3
# ---------------------------------------------------------

b2_b3 = df[
    (df["true_class"] == "beaufort_2")
    & (df["predicted_class"] == "beaufort_3")
].copy()

print("=" * 75)
print("B2 -> B3 ERRORS BY SOURCE")
print("=" * 75)
print()

b2_counts = (
    b2_b3["source"]
    .value_counts()
    .reset_index()
)

b2_counts.columns = ["source", "errors"]

b2_counts["percentage"] = (
    b2_counts["errors"] / len(b2_b3) * 100
)

print(b2_counts.head(20).to_string(index=False))
print()


# ---------------------------------------------------------
# All errors
# ---------------------------------------------------------

print("=" * 75)
print("ALL ERRORS BY SOURCE")
print("=" * 75)
print()

all_counts = (
    df["source"]
    .value_counts()
    .reset_index()
)

all_counts.columns = ["source", "errors"]

all_counts["percentage"] = (
    all_counts["errors"] / len(df) * 100
)

print(all_counts.head(30).to_string(index=False))
print()


# ---------------------------------------------------------
# Source x error pair
# ---------------------------------------------------------

print("=" * 75)
print("SOURCE x ERROR TYPE")
print("=" * 75)
print()

pair_table = pd.crosstab(
    df["source"],
    [df["true_class"], df["predicted_class"]]
)

pair_table["TOTAL_ERRORS"] = pair_table.sum(axis=1)

pair_table = pair_table.sort_values(
    "TOTAL_ERRORS",
    ascending=False
)

print(pair_table.head(30).to_string())
print()


# ---------------------------------------------------------
# Confidence by source for B3 -> B2
# ---------------------------------------------------------

print("=" * 75)
print("B3 -> B2 CONFIDENCE BY SOURCE")
print("=" * 75)
print()

confidence_by_source = (
    b3_b2
    .groupby("source")
    .agg(
        errors=("confidence", "count"),
        mean_confidence=("confidence", "mean"),
        median_confidence=("confidence", "median"),
    )
    .sort_values("errors", ascending=False)
)

confidence_by_source["mean_confidence"] *= 100
confidence_by_source["median_confidence"] *= 100

print(
    confidence_by_source
    .head(20)
    .to_string()
)

print()

print("=" * 75)
print("ANALYSIS COMPLETE")
print("=" * 75)