import json

p = r"..\datasets\raw\geomagnetic\bou_20230101.json"

with open(p, encoding="utf-8") as f:
    d = json.load(f)

print("TOP-LEVEL KEYS:")
for k in d.keys():
    v = d[k]
    if isinstance(v, list):
        print(f"  {k}: list, length={len(v)}")
    else:
        print(f"  {k}: {type(v).__name__}")

print("\nPOSSIBLE DATA FIELDS:")
for k in ["values", "data", "observations", "components"]:
    if k in d:
        print(f"\n{k}:")
        print(d[k][:5] if isinstance(d[k], list) else d[k])

print("\nFIRST 5 VALUES FROM ALL LIST FIELDS:")
for k, v in d.items():
    if isinstance(v, list):
        print(f"\n{k}:")
        print(v[:5])
