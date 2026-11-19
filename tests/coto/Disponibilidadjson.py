import json
from collections import Counter
F = "D:/Escritorio/MARKETMAX/COTO/coto_catalogo_v1.jsonl"
avail = Counter()
total = 0
for line in open(F, encoding="utf-8"):
    p = json.loads(line)
    total += 1
    avail[p["available"]] += 1
print(f"Total: {total}")
print(f"available=True:  {avail[True]} ({avail[True]/total*100:.1f}%)")
print(f"available=False: {avail[False]} ({avail[False]/total*100:.1f}%)")