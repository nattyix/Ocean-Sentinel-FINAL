import csv

p = r"..\datasets\raw\geomagnetic\bou_2023_02.csv"

shown = 0

with open(p, newline="", encoding="utf-8") as f:
    reader = csv.reader(f)

    for row in reader:
        if len(row) < 5:
            continue

        if any(value == "99999.0000" for value in row[1:5]):
            print(row)

            shown += 1

            if shown >= 15:
                break
