# coto_stats.py
import json
from collections import Counter
from pathlib import Path

FILE = Path(__file__).resolve().parent / "coto_catalogo_v1.jsonl"
total = con_price = disponibles = con_cats = 0
con_779 = con_ean_valido = 0
ean_prefix = Counter()
precios = []

for line in FILE.open(encoding="utf-8"):
    p = json.loads(line)
    total += 1
    if p["price"] is not None: con_price += 1
    if p["available"]: disponibles += 1
    if p["cats"]: con_cats += 1
    ean = p["ean"] or ""
    if ean.startswith("779"): con_779 += 1
    if len(ean) in (8, 12, 13, 14): con_ean_valido += 1
    if ean: ean_prefix[ean[:3]] += 1
    if p["price"]: precios.append(p["price"])

print(f"Total:            {total}")
print(f"Con price:        {con_price}")
print(f"Con available:    {disponibles}")
print(f"Con cats:         {con_cats}")
print(f"Con EAN 779 (AR): {con_779}")
print(f"Con EAN válido:   {con_ean_valido}")
print(f"Top prefijos EAN: {ean_prefix.most_common(10)}")
if precios:
    s = sorted(precios)
    print(f"Precio:           min=${s[0]:.0f}  med=${s[len(s)//2]:.0f}  max=${s[-1]:.0f}")