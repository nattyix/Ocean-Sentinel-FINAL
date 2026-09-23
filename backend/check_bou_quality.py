import csv

p = r"..\datasets\raw\geomagnetic\bou_20230101.csv"

with open(p, newline="", encoding="utf-8") as f:
    rows = list(csv.reader(f))

print("Total rows:", len(rows))

valid_f = []
invalid_f = 0

for row in rows:
    if len(row) < 5:
        continue

    try:
        f_value = float(row[4])

        if f_value == 99999.0:
            invalid_f += 1
        else:
            valid_f.append(f_value)

    except ValueError:
        pass

print("Valid F values:", len(valid_f))
print("Invalid F values:", invalid_f)

if valid_f:
    print("Minimum F:", min(valid_f))
    print("Maximum F:", max(valid_f))
    print("First valid F:", valid_f[0])
    print("Last valid F:", valid_f[-1])
