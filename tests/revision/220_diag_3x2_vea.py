"""El 3x2 de VEA mostrado como 33%Dto: que devuelve la API de promociones."""
import importlib.util
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

EAN = "7790580116873"

item_id = None
with open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl",
          encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        if d.get("ean") == EAN:
            item_id = d.get("item_id")
            print("=== JSONL de VEA ===")
            for k in ("ean", "name", "price", "price_final", "list_price",
                      "discount", "promo_name", "available"):
                if k in d:
                    print(f"  {k}: {d[k]}")
            break

if not item_id:
    print("no esta en el JSONL")
    sys.exit(1)

print()
print(f"item_id: {item_id}")
print("=== promo cruda de la API ===")
spec = importlib.util.spec_from_file_location(
    "vp", r"D:\Escritorio\MARKETMAX\VEA\VEA_promotions.py")
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

promos = vp.get_promos([str(item_id)])
p = promos.get(str(item_id))
if not p:
    print("  sin promo")
else:
    for k, v in p.items():
        print(f"  {k}: {v}")
