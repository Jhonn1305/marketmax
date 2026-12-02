"""Por que Jumbo muestra '-' en Ver mas aunque la tabla principal lo usa.

El producto 7896359015160 sale en la tabla con 4 supers, pero en el modal
Jumbo dice '-'. Hay que ver:
  1. que devuelve /api/product_links para ese EAN
  2. que devuelve /api/history (si Jumbo tiene puntos)
  3. si el problema es que Jumbo tiene precio NULL en store_prices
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
API = "http://127.0.0.1:3000"
DB = BASE / "db" / "marketmax.db"
EAN = "7896359015160"


def get(ruta):
    with urllib.request.urlopen(f"{API}{ruta}", timeout=60) as r:
        return json.loads(r.read())


print(f"=== /api/product_links/{EAN} ===")
print(json.dumps(get(f"/api/product_links/{EAN}"), ensure_ascii=False, indent=1))

print(f"\n=== /api/history/{EAN} ===")
h = get(f"/api/history/{EAN}")
print(f"  {len(h)} fechas")
for d in h[-3:]:
    print(f"   {d['date']}: {json.dumps(d.get('prices'), ensure_ascii=False)[:200]}")

print(f"\n=== store_prices en la base ===")
con = sqlite3.connect(DB)
for r in con.execute("SELECT store_id, price, available, link FROM store_prices WHERE ean=?",
                     (EAN,)):
    print(f"  {r[0]:10} price={r[1]} stock={r[2]} link={'SI' if r[3] else 'NO'}")

print(f"\n=== price_history en la base ===")
for r in con.execute("SELECT date, store_id, price, available FROM price_history "
                     "WHERE ean=? ORDER BY date", (EAN,)):
    print(f"  {r[0]} {r[1]:10} price={r[2]} stock={r[3]}")
con.close()
