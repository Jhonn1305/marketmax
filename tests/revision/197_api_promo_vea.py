"""Que devuelve la API de promociones de VEA para la camisa URB."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(r"D:\Escritorio\MARKETMAX\VEA")))

import importlib.util

spec = importlib.util.spec_from_file_location(
    "vp", r"D:\Escritorio\MARKETMAX\VEA\VEA_promotions.py")
vp = importlib.util.module_from_spec(spec)
# El modulo corre main() en __main__, asi que importarlo no ejecuta nada.
spec.loader.exec_module(vp)

EAN = "38597756"
item_id = None
with open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl",
          encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        if d.get("ean") == EAN:
            item_id = d.get("item_id")
            print("item_id del JSONL:", item_id)
            print("price (regular)  :", d.get("price"))
            print("list_price       :", d.get("list_price"))
            print("price_final      :", d.get("price_final"))
            print("discount         :", d.get("discount"))
            break

if not item_id:
    print("no se encontro el EAN")
    sys.exit(1)

print()
print("=== consultando la API de promociones ===")
promos = vp.get_promos([str(item_id)])
p = promos.get(str(item_id))
if not p:
    print("  no devolvio promo para ese SKU")
else:
    for k, v in p.items():
        print(f"  {k}: {v}")

print()
print("=== calculo del scraper ===")
base = 37990.0
if p and p.get("effectiveDiscount"):
    eff = float(p["effectiveDiscount"])
    print(f"  effectiveDiscount = {eff}")
    print(f"  price_final = {base} * (1 - {eff}) = {round(base*(1-eff), 2)}")
print(f"  lo que muestra VEA: 14990  -> equivale a {round((1-14990/base)*100, 1)}% de descuento")
print(f"  14990 / 37990 = {14990/base:.4f}")
