from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent

CSV_PATH = (
    BACKEND_DIR.parent
    / "models"
    / "artifacts"
    / "cv"
    / "error_analysis"
    / "misclassified_images.csv"
)


# ---------------------------------------------------------------------
# Load error-analysis data
# ---------------------------------------------------------------------

if not CSV_PATH.exists():
    raise FileNotFoundError(
        f"Could not find:\n{CSV_PATH}"
    )

df = pd.read_csv(CSV_PATH)

print("=" * 70)
print("CV ERROR ANALYSIS")
print("=" * 70)

print()
print(f"Misclassified images in report: {len(df)}")

print()
print("CSV columns:")
print(df.columns.tolist())


# ---------------------------------------------------------------------
# Find actual/predicted columns
# ---------------------------------------------------------------------

actual_candidates = [
    "true_class",
    "actual_class",
    "true",
    "actual",
    "target",
]

predicted_candidates = [
    "predicted_class",
    "pred_class",
    "predicted",
    "prediction",
]


actual_col = next(
    (c for c in actual_candidates if c in df.columns),
    None,
)

predicted_col = next(
    (c for c in predicted_candidates if c in df.columns),
    None,
)


if actual_col is None or predicted_col is None:
    raise ValueError(
        "\nCould not identify actual/predicted columns.\n"
        f"Available columns: {df.columns.tolist()}"
    )


print()
print(f"Actual class column:    {actual_col}")
print(f"Predicted class column: {predicted_col}")


# ---------------------------------------------------------------------
# Normalize class names
# ---------------------------------------------------------------------

def normalize_class(value):
    value = str(value).lower().strip()

    replacements = {
        "0": "beaufort_1",
        "1": "beaufort_2",
        "2": "beaufort_3",
        "3": "beaufort_4",
        "b1": "beaufort_1",
        "b2": "beaufort_2",
        "b3": "beaufort_3",
        "b4": "beaufort_4",
        "beaufort 1": "beaufort_1",
        "beaufort 2": "beaufort_2",
        "beaufort 3": "beaufort_3",
        "beaufort 4": "beaufort_4",
    }

    return replacements.get(value, value)


df["actual_normalized"] = df[actual_col].apply(
    normalize_class
)

df["predicted_normalized"] = df[predicted_col].apply(
    normalize_class
)


classes = [
    "beaufort_1",
    "beaufort_2",
    "beaufort_3",
    "beaufort_4",
]


# ---------------------------------------------------------------------
# Confusion information from misclassified samples
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("MISCLASSIFICATION BREAKDOWN")
print("=" * 70)

pair_counts = (
    df.groupby(
        [
            "actual_normalized",
            "predicted_normalized",
        ]
    )
    .size()
    .reset_index(name="count")
    .sort_values(
        "count",
        ascending=False,
    )
)


print()

for _, row in pair_counts.iterrows():

    actual = row["actual_normalized"]
    predicted = row["predicted_normalized"]
    count = int(row["count"])

    print(
        f"{actual} -> {predicted}: "
        f"{count} errors"
    )


# ---------------------------------------------------------------------
# Per-class error totals
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("ERRORS BY ACTUAL CLASS")
print("=" * 70)

for class_name in classes:

    class_errors = df[
        df["actual_normalized"] == class_name
    ]

    print()
    print(
        f"{class_name}: "
        f"{len(class_errors)} misclassified"
    )

    if len(class_errors) == 0:
        print("  No errors found.")
        continue

    counts = (
        class_errors["predicted_normalized"]
        .value_counts()
    )

    for predicted, count in counts.items():

        print(
            f"  -> {predicted}: "
            f"{int(count)}"
        )


# ---------------------------------------------------------------------
# Adjacent-class errors
# ---------------------------------------------------------------------

adjacent_pairs = {
    ("beaufort_1", "beaufort_2"),
    ("beaufort_2", "beaufort_1"),
    ("beaufort_2", "beaufort_3"),
    ("beaufort_3", "beaufort_2"),
    ("beaufort_3", "beaufort_4"),
    ("beaufort_4", "beaufort_3"),
}


adjacent_errors = 0

for _, row in pair_counts.iterrows():

    pair = (
        row["actual_normalized"],
        row["predicted_normalized"],
    )

    if pair in adjacent_pairs:
        adjacent_errors += int(row["count"])


total_errors = len(df)


print()
print("=" * 70)
print("ERROR STRUCTURE")
print("=" * 70)

print()
print(f"Total misclassified images: {total_errors}")
print(
    f"Adjacent-class errors:      "
    f"{adjacent_errors}"
)

if total_errors > 0:

    percentage = (
        adjacent_errors
        / total_errors
        * 100
    )

    print(
        f"Adjacent errors:            "
        f"{percentage:.2f}%"
    )


# ---------------------------------------------------------------------
# B3-specific analysis
# ---------------------------------------------------------------------

b3_errors = df[
    df["actual_normalized"] == "beaufort_3"
]

print()
print("=" * 70)
print("BEAUFORT 3 ANALYSIS")
print("=" * 70)

print()
print(
    f"B3 misclassified images: "
    f"{len(b3_errors)}"
)

if len(b3_errors) > 0:

    print()
    print("B3 predictions:")

    b3_predictions = (
        b3_errors["predicted_normalized"]
        .value_counts()
    )

    for predicted, count in b3_predictions.items():

        percentage = (
            count
            / len(b3_errors)
            * 100
        )

        print(
            f"  B3 -> {predicted}: "
            f"{int(count)} "
            f"({percentage:.2f}%)"
        )


# ---------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------

print()
print("=" * 70)
print("SUMMARY")
print("=" * 70)

print(
    """
The current CV model's main weakness is not random
classification failure. The error pattern shows which
neighbouring Beaufort classes are visually difficult to
separate.

This report will be used to guide the next model-improvement
experiment rather than changing the training pipeline blindly.
"""
)

print()