import json, sys
from pathlib import Path

f = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl")

WANT = {"342076", "11341", "11312", "11289", "11344", "138938"}
rows = []
with open(f, encoding="utf-8") as fh:
    for line in fh:
        d = json.loads(line)
        if str(d.get("item_id")) in WANT:
            rows.append(d)

for d in sorted(rows, key=lambda x: str(x.get("item_id"))):
    base = d.get("price")
    final = d.get("price_final")
    print(f"{d.get('item_id'):>8} base={base!s:>10} final={final!s:>10} "
          f"lista={d.get('list_price')!s:>10} desc={d.get('discount')!s:>6} "
          f"avail={d.get('available')} {str(d.get('name'))[:40]}")

print("---")
print("total lineas:", sum(1 for _ in open(f, encoding="utf-8")))
