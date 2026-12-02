"""Revisar los dos puntos raros del catálogo:
  1. los 33 precios absurdos (el mínimo es $10)
  2. los 2358 de EAN de 12 dígitos (el estándar es 13)

Los EAN de 12 son UPC (formato de EE.UU. sin el dígito de control delantero).
Pueden ser válidos, pero hay que verlos: si son basura, ensucian el cruce.

Los precios de $10 seguro son un error de datos del sitio (o un placeholder).
"""
import json
import sys
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

JSONL = Path(__file__).resolve().parent.parent.parent / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"
filas = [json.loads(l) for l in JSONL.open(encoding="utf-8") if l.strip()]

print("=== precios absurdos (< $100 o > $50M) ===")
raros = [f for f in filas if f["price"] and (f["price"] < 100 or f["price"] > 5e7)]
for f in raros[:20]:
    print(f"  ${f['price']:<14,.2f} {str(f['name'])[:50]:50} ean={f['ean']} "
          f"stock={f['available']}")

print(f"\n  total: {len(raros)}")
print("  por rango:")
for etiqueta, cond in (("menos de $100", lambda p: p < 100),
                       ("$100 a $1.000", lambda p: 100 <= p < 1000),
                       ("mas de $50.000.000", lambda p: p > 5e7)):
    n = sum(1 for f in filas if f["price"] and cond(f["price"]))
    print(f"    {etiqueta:22} {n}")

print("\n=== EAN de 12 dígitos: son UPC válidos o basura? ===")
doce = [f for f in filas if len(f["ean"]) == 12]
print(f"  total: {len(doce)}")
for f in doce[:10]:
    print(f"  {f['ean']:15} {str(f['name'])[:54]}")

print("\n  por categoría:")
cats = Counter()
for f in doce:
    c = (f.get("cats") or [["?"]])[0]
    cats[c[0].split("/")[1] if c and c[0].count("/") > 1 else "?"] += 1
for c, n in cats.most_common(6):
    print(f"    {n:>5}  {c}")

# Los EAN de 12 que empiezan con 2 son "EAN interno sin dígito de control"
prefijos = Counter(f["ean"][:2] for f in doce)
print(f"\n  prefijos (2 primeros dígitos): {dict(prefijos.most_common(8))}")
print("  (los que empiezan con 2 suelen ser códigos internos de la cadena)")
