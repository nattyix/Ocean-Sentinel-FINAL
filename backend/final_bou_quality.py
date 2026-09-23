import csv
from pathlib import Path

folder = Path(r"..\datasets\raw\geomagnetic")

total = 0
usable = 0
missing = 0

for p in sorted(folder.glob("bou_2023_??.csv")):
    with open(p, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)

        for row in reader:
            if len(row) < 5:
                continue

            total += 1

            try:
                x = float(row[1])
                y = float(row[2])
                z = float(row[3])
                f_value = float(row[4])

                if all(v != 99999.0 for v in (x, y, z, f_value)):
                    usable += 1
                else:
                    missing += 1

            except ValueError:
                missing += 1

print("Full-year BOU quality")
print("----------------------")
print("Total observations:", total)
print("Usable X/Y/Z/F:", usable)
print("Missing/invalid:", missing)
print("Usable percentage:", round(usable / total * 100, 3))
