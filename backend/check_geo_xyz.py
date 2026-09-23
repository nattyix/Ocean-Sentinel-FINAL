import csv
import math
from pathlib import Path

folder = Path(r"..\datasets\raw\geomagnetic")

files = sorted(folder.glob("bou_2023_??.csv"))

print("MONTHLY X/Y/Z QUALITY")
print("-" * 70)

for p in files:
    total = 0
    valid_xyz = 0
    invalid_xyz = 0
    missing_f = 0
    derived_f = []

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

                xyz_ok = all(math.isfinite(v) for v in (x, y, z))

                if xyz_ok and not any(v == 99999.0 for v in (x, y, z)):
                    valid_xyz += 1

                    if f_value == 99999.0:
                        missing_f += 1
                        derived = math.sqrt(x*x + y*y + z*z)
                        derived_f.append(derived)
                else:
                    invalid_xyz += 1

            except (ValueError, OverflowError):
                invalid_xyz += 1

    print(
        f"{p.name}: "
        f"rows={total}, "
        f"valid_XYZ={valid_xyz}, "
        f"invalid_XYZ={invalid_xyz}, "
        f"missing_F_but_valid_XYZ={missing_f}"
    )

    if derived_f:
        print(
            f"    Derived F range: "
            f"{min(derived_f):.4f} - {max(derived_f):.4f} nT"
        )

print()
print("IMPORTANT: bou_2023_Q1.csv is intentionally excluded.")
