import csv
from pathlib import Path
from collections import Counter

folder = Path(r"..\datasets\raw\geomagnetic")

all_timestamps = []

for p in sorted(folder.glob("bou_2023_??.csv")):
    timestamps = []

    with open(p, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)

        for row in reader:
            if len(row) >= 5:
                timestamps.append(row[0])

    counts = Counter(timestamps)
    duplicates = sum(count - 1 for count in counts.values() if count > 1)

    print(f"{p.name}:")
    print(f"  rows: {len(timestamps)}")
    print(f"  unique timestamps: {len(counts)}")
    print(f"  duplicate rows: {duplicates}")

    all_timestamps.extend(timestamps)

overall_counts = Counter(all_timestamps)
overall_duplicates = sum(
    count - 1 for count in overall_counts.values() if count > 1
)

print()
print("FULL YEAR")
print("---------")
print("Total rows:", len(all_timestamps))
print("Unique timestamps:", len(overall_counts))
print("Duplicate rows:", overall_duplicates)
