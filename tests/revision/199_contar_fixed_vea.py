"""De los productos con promo en VEA, cuantos son PRECIO FIJO.

En precio fijo el campo `value` es el precio final exacto y `effectiveDiscount`
es un redondeo que puede no coincidir. Ej: camisa URB, value=14990 (real),
effectiveDiscount=0.61 -> 14816,10 en vez de 14990.
"""
import importlib.util
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

spec = importlib.util.spec_from_file_location(
    "vp", r"D:\Escritorio\MARKETMAX\VEA\VEA_promotions.py")
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

productos = []
with open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl",
          encoding="utf-8") as f:
    for l in f:
        productos.append(json.loads(l))

con_item = [p for p in productos
            if p.get("price") and p.get("item_id")]
ids = [str(p["item_id"]) for p in con_item]
lotes = [ids[i:i + 2000] for i in range(0, len(ids), 2000)]
print(f"consultando {len(ids)} SKUs en {len(lotes)} lotes...")

promos = {}
for lote in lotes:
    promos.update(vp.get_promos(lote))
print(f"promos recibidas: {len(promos)}")

fixed = pct = otro = 0
ejemplos_fixed = []
errores = []

for p in con_item:
    pr = promos.get(str(p["item_id"]))
    if not pr:
        continue
    cat = (pr.get("categoryType") or pr.get("discountType") or "").lower()
    if cat == "fixed_price":
        fixed += 1
        valor = pr.get("value")
        eff = pr.get("effectiveDiscount")
        # Lo que calcularia el scraper hoy
        calc = round(p["price"] * (1 - float(eff)), 2) if eff else p["price"]
        real = float(valor) if valor else None
        if real and abs(calc - real) > 1:
            errores.append((p.get("name"), p["price"], eff, calc, real))
        if len(ejemplos_fixed) < 5:
            ejemplos_fixed.append((p.get("name"), p["price"], eff, calc, real))
    elif pr.get("effectiveDiscount"):
        pct += 1
    else:
        otro += 1

print()
print(f"  promo de PRECIO FIJO : {fixed}")
print(f"  promo de porcentaje  : {pct}")
print(f"  otro tipo            : {otro}")
print()
print("=== ejemplos de precio fijo ===")
for n, base, eff, calc, real in ejemplos_fixed:
    dif = "" if real is None or abs(calc - real) < 1 else f"  <-- MAL ($ {calc} vs $ {real})"
    print(f"  {str(n)[:42]:<44} base={base:>9} eff={eff} calc={calc:>9} real={real}{dif}")

print()
print(f"=== precios MAL calculados: {len(errores)} de {fixed} con precio fijo ===")
for n, base, eff, calc, real in errores[:10]:
    print(f"  {str(n)[:42]:<44} ${calc:>9} deberia ser ${real}")
