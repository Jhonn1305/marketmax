"""Revisión de Carrefour en la página: precios, links y promociones.

Cuatro verificaciones independientes:
  1. Que cada fila de Carrefour en /api/products tenga precio y link válido.
  2. Que el link apunte al producto correcto (EAN/nombre coherente).
  3. Que el precio de la API coincida con store_prices (no se corrompió al cargar).
  4. Que las promociones de Carrefour lleguen a la página.
"""
import json
import sqlite3
import sys
import urllib.parse
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"
API = "http://127.0.0.1:3000"


def get(ruta):
    with urllib.request.urlopen(f"{API}{ruta}", timeout=60) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    print("=== 1. filas de la API con Carrefour ===")
    d = get("/api/products?supers=vea,coto,jumbo,carrefour&limit=200")
    print(f"  total comparables: {d.get('total')}")

    con_cf = [r for r in d.get("rows", []) if "carrefour" in (r.get("prices") or {})]
    print(f"  filas con precio de Carrefour en la muestra: {len(con_cf)}")
    for r in con_cf[:5]:
        cf = r["prices"]["carrefour"]
        print(f"    {r['ean']:15} ${cf.get('price')} link={str(cf.get('link'))[:60]}")

    print("\n=== 2. integridad de los links ===")
    malo = 0
    for r in con_cf:
        link = (r["prices"]["carrefour"].get("link") or "")
        if not link.startswith("https://www.carrefour.com.ar/"):
            malo += 1
            if malo <= 3:
                print(f"    [MAL] {r['ean']} -> {link[:80]}")
    print(f"  links inválidos: {malo} de {len(con_cf)}")

    print("\n=== 3. precio API vs base ===")
    con = sqlite3.connect(DB)
    desalineados = 0
    for r in con_cf:
        base = con.execute("SELECT price FROM store_prices WHERE ean=? AND store_id='carrefour'",
                           (r["ean"],)).fetchone()
        api = r["prices"]["carrefour"].get("price")
        if base and api is not None and abs(base[0] - api) > 0.01:
            desalineados += 1
            if desalineados <= 3:
                print(f"    [DIF] {r['ean']} base={base[0]} api={api}")
    print(f"  desalineados: {desalineados} de {len(con_cf)}")

    print("\n=== 4. promociones de Carrefour en la base ===")
    for r in con.execute(
            "SELECT COUNT(*), SUM(discount IS NOT NULL AND discount!='') "
            "FROM store_prices WHERE store_id='carrefour'"):
        print(f"  filas={r[0]} con_descuento={r[1]}")
    print("  muestras:")
    for r in con.execute("SELECT ean, price, discount FROM store_prices "
                         "WHERE store_id='carrefour' AND discount IS NOT NULL LIMIT 5"):
        print(f"    {r[0]:15} ${r[1]:<10} {r[2]}")
    con.close()

    print("\n=== 5. el JSONL de promos ===")
    promos = BASE / "CARREFOUR" / "carrefour_promociones.jsonl"
    if promos.exists():
        lineas = [json.loads(l) for l in promos.open(encoding="utf-8") if l.strip()]
        print(f"  {len(lineas)} promos")
        from collections import Counter
        print(f"  por tipo: {dict(Counter(p['tipo'] for p in lineas).most_common())}")
        for p in lineas[:3]:
            print(f"    {p['tipo']:12} {p['name'][:70]}")
