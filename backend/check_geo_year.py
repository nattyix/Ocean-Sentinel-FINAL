import csv
from pathlib import Path

folder = Path(r"..\datasets\raw\geomagnetic")

files = sorted(folder.glob("bou_2023_??.csv"))

total_rows = 0
valid_f = 0
invalid_f = 0

print("MONTHLY CHECK")
print("-" * 50)

for p in files:
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    valid = 0
    invalid = 0

    for row in rows:
        if len(row) < 5:
            continue

        try:
            f_value = float(row[4])

            if f_value == 99999.0:
                invalid += 1
            else:
                valid += 1
        except ValueError:
            pass

    total_rows += len(rows)
    valid_f += valid
    invalid_f += invalid

    print(f"{p.name}: rows={len(rows)}, valid_F={valid}, invalid_F={invalid}")

print()
print("FULL YEAR")
print("-" * 50)
print("Files found:", len(files))
print("Total rows:", total_rows)
print("Valid F:", valid_f)
print("Invalid F:", invalid_f)

if total_rows:
    print("Valid percentage:", round(valid_f / total_rows * 100, 3))
