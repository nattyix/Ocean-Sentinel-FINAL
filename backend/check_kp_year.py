import re
from pathlib import Path

folder = Path(r"..\datasets\raw\geomagnetic")

total_intervals = 0
storm_intervals = 0
storm_days = set()

for p in sorted(folder.glob("NOAA_2023Q*_DGD.txt")):
    file_intervals = 0
    file_storms = 0
    file_days = set()

    with open(p, encoding="utf-8") as f:
        for line in f:
            if not re.match(r"^\d{4}\s+\d{2}\s+\d{2}", line):
                continue

            parts = line.split()

            if len(parts) < 8:
                continue

            date = "-".join(parts[:3])
            kp_values = parts[-8:]

            for kp_text in kp_values:
                try:
                    kp = float(kp_text)
                except ValueError:
                    continue

                file_intervals += 1
                total_intervals += 1

                if kp >= 5.0:
                    file_storms += 1
                    storm_intervals += 1
                    file_days.add(date)
                    storm_days.add(date)

    print(f"{p.name}:")
    print(f"  Kp intervals: {file_intervals}")
    print(f"  Storm intervals: {file_storms}")
    print(f"  Storm days: {len(file_days)}")
    print()

print("FULL 2023")
print("---------")
print("Total Kp intervals:", total_intervals)
print("Storm intervals (Kp >= 5):", storm_intervals)
print("Storm days:", len(storm_days))
print("Storm percentage:", round(storm_intervals / total_intervals * 100, 2))
