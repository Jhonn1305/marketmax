"""Verificación final del catalogo de Carrefour ya generado.

Comprueba 4 cosas sobre el JSONL real:
  1. cuántos productos y cuántos comparables (tienen precio y stock)
  2. que no haya precios absurdos ni descuentos imposibles
  3. que la distribución por categoría sea sensata (no todo de una)
  4. que el EAN sea válido y no se repita
"""
import json
import sys
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

AQUI = Path(__file__).resolve().parent
JSONL = AQUI.parent.parent / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"

if not JSONL.exists():
    print("no existe el JSONL")
    raise SystemExit(1)

filas = []
with JSONL.open(encoding="utf-8") as f:
    for linea in f:
        if linea.strip():
            filas.append(json.loads(linea))

print(f"=== {len(filas)} productos ===")
disp = sum(1 for f in filas if f["available"])
dto = sum(1 for f in filas if f["discount"])
cond = sum(1 for f in filas if f.get("promociones"))
precio = [f["price"] for f in filas if f["price"]]
print(f"  con stock:      {disp} ({100 * disp / len(filas):.1f}%)")
print(f"  con descuento real: {dto} ({100 * dto / len(filas):.1f}%)")
print(f"  con promo condicional: {cond} ({100 * cond / len(filas):.1f}%)")
print(f"  precio min/max/mediana: ${min(precio):,.0f} / ${max(precio):,.0f} / "
      f"${sorted(precio)[len(precio) // 2]:,.0f}")

print("\n=== integridad ===")
eans = [f["ean"] for f in filas]
print(f"  EAN únicos: {len(set(eans))} de {len(eans)}"
      f"{'  OK' if len(set(eans)) == len(eans) else '  <-- HAY DUPLICADOS'}")
largos = Counter(len(e) for e in eans)
print(f"  largos de EAN: {dict(largos)}")
raros = [f for f in filas if not f["ean"].isdigit()]
print(f"  EAN no numéricos: {len(raros)}")

absurdos = [f for f in filas if f["price"] and not (50 <= f["price"] <= 1e8)]
print(f"  precios absurdos: {len(absurdos)}")
mal_dto = [f for f in filas if f["discount"] and not (
    f["list_price"] and f["list_price"] > f["price"])]
print(f"  descuento sin lista mayor: {len(mal_dto)}")
sin_link = [f for f in filas if not f.get("link")]
print(f"  sin link: {len(sin_link)}")

print("\n=== por categoría (top 12) ===")
cats = Counter()
for f in filas:
    c = (f.get("cats") or [["?"]])[0]
    cats[c[0].split("/")[1] if c and c[0].count("/") > 1 else "?"] += 1
for c, n in cats.most_common(12):
    print(f"  {n:>6}  {c}")

print("\n=== muestra de descuentos reales ===")
for f in [x for x in filas if x["discount"]][:6]:
    print(f"  {str(f['name'])[:44]:44} ${f['price']:<9} (antes ${f['list_price']}) "
          f"{f['discount']}")
