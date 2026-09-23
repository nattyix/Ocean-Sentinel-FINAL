import re

p = r"..\datasets\raw\geomagnetic\NOAA_2023Q1_DGD.txt"

storm_intervals = 0
total_intervals = 0
storm_days = set()

with open(p, encoding="utf-8") as f:
    for line in f:
        if not re.match(r"^\d{4}\s+\d{2}\s+\d{2}", line):
            continue

        parts = line.split()

        # The final 8 fields are the planetary 3-hourly Kp values.
        date = "-".join(parts[:3])
        kp_values = parts[-8:]

        for kp_text in kp_values:
            try:
                kp = float(kp_text)
            except ValueError:
                continue

            total_intervals += 1

            if kp >= 5.0:
                storm_intervals += 1
                storm_days.add(date)

print("Total Kp intervals:", total_intervals)
print("Storm intervals (Kp >= 5):", storm_intervals)
print("Storm days:", len(storm_days))
print("Storm percentage:", round(storm_intervals / total_intervals * 100, 2))
