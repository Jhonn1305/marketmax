"""Que promo devuelve Jumbo para el Vaso Valencia (4x3 mostrado como -25%)."""
import importlib.util
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

spec = importlib.util.spec_from_file_location(
    "jp", r"D:\Escritorio\MARKETMAX\JUMBO\Jumbo_promotions.py")
jp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jp)

EAN = "7891155669333"
sku = None
with open(r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl",
          encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        if d.get("ean") == EAN:
            sku = str(d.get("sku") or d.get("id") or "")
            print("sku:", sku)
            print("price:", d.get("price"))
            print("price_final:", d.get("price_final"))
            print("discount:", d.get("discount"))
            break

if not sku:
    print("no encontrado")
    sys.exit(1)

print()
print("=== promo cruda de la API ===")
promos = jp.get_promos([sku])
p = promos.get(sku)
if not p:
    print("  sin promo")
else:
    for k, v in p.items():
        print(f"  {k}: {v}")

print()
print("=== como lo interpreta el scraper ===")
if p:
    print("  interpretar():", jp.interpretar(p))
