"""¿Esos precios altos de Carrefour son reales?

Ejemplos que llaman la atención:
    199272074908    $3.407.110,60   -20%
    758890949014    $365.024        -32%
    7796448082823   $1.036.999      -60%

Hay que ver:
  1. qué productos son (¿son reales? ¿son gift cards o electro caro?)
  2. si el link abre y muestra ESE precio
  3. si hay un problema de unidades en algún subconjunto
"""
import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"
JSONL = BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"

# Cargar el JSONL por EAN
por_ean = {}
with JSONL.open(encoding="utf-8") as f:
    for linea in f:
        if linea.strip():
            o = json.loads(linea)
            por_ean[o["ean"]] = o

con = sqlite3.connect(DB)
print("=== los precios altos: qué son? ===")
for ean, precio, dto in con.execute(
        "SELECT ean, price, discount FROM store_prices "
        "WHERE store_id='carrefour' AND price > 900000 ORDER BY price DESC LIMIT 12"):
    o = por_ean.get(ean) or {}
    link = o.get("link") or ""
    print(f"  ${precio:>14,.2f} {str(dto):>5}  {str(o.get('name'))[:44]:44} {link[:52]}")

print("\n=== distribución de precios de Carrefour ===")
filas = con.execute("SELECT price FROM store_prices WHERE store_id='carrefour' "
                    "AND price IS NOT NULL").fetchall()
precios = sorted(p[0] for p in filas)
import statistics
print(f"  n={len(precios)}")
for etiqueta, v in (("min", precios[0]), ("p25", precios[len(precios)//4]),
                    ("mediana", statistics.median(precios)),
                    ("p75", precios[3*len(precios)//4]),
                    ("p99", precios[int(len(precios)*0.99)]),
                    ("max", precios[-1])):
    print(f"  {etiqueta:8} ${v:,.2f}")

print("\n=== cuántos pasan los $1.000.000 ===")
caros = [p for p in precios if p > 1_000_000]
muycaros = [p for p in precios if p > 5_000_000]
print(f"  > $1.000.000 : {len(caros)} ({100*len(caros)/len(precios):.1f}%)")
print(f"  > $5.000.000 : {len(muycaros)} ({100*len(muycaros)/len(precios):.2f}%)")

print("\n=== comparación con Jumbo y COTO (para ver si es normal) ===")
for sid in ("coto", "jumbo", "carrefour"):
    r = con.execute("SELECT COUNT(*), AVG(price), MAX(price) FROM store_prices "
                    f"WHERE store_id=? AND price IS NOT NULL", (sid,)).fetchone()
    print(f"  {sid:10} n={r[0]:<6} promedio=${r[1]:>12,.0f} max=${r[2]:>14,.0f}")
con.close()

print("\n=== ¿el link abre? (probando 3) ===")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
probados = 0
for ean, o in list(por_ean.items()):
    link = o.get("link")
    if not link or not (o.get("price") or 0) > 900000:
        continue
    try:
        req = urllib.request.Request(link, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            html = r.read().decode("utf-8", "replace")
        estado = r.status
        tiene = "InStock" in html or "OutOfStock" in html
        print(f"  HTTP {estado} {len(html):>8} B jsonld={tiene} {o['name'][:40]}")
    except Exception as e:
        print(f"  ERROR {type(e).__name__} {link[:60]}")
    probados += 1
    if probados >= 3:
        break
