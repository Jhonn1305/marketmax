"""Diagnóstico del gráfico congelado y de la tabla de "Ver más".

Sospechas a confirmar con datos reales:
  1. /api/history devuelve las mismas series para cualquier producto
     (currentChart.destroy() y el modal reusan estado)
  2. Jumbo/Carrefour no aparecen porque sus filas de price_history son nulas
  3. la tabla de "Ver más" muestra solo los supers que tienen link o precio,
     por eso a veces hay 2, a veces 3 y a veces 4
"""
import json
import sqlite3
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"
API = "http://127.0.0.1:3000"


def get(ruta):
    with urllib.request.urlopen(f"{API}{ruta}", timeout=60) as r:
        return json.loads(r.read())


con = sqlite3.connect(DB)

print("=== 1. price_history: cuantos puntos por super ===")
for r in con.execute("SELECT store_id, COUNT(*), MIN(date), MAX(date) "
                     "FROM price_history GROUP BY store_id"):
    print(f"  {r[0]:10} puntos={r[1]:<7} desde={r[2]} hasta={r[3]}")

print("\n=== 2. filas con precio NULL (las que rompen el grafico) ===")
for r in con.execute("SELECT store_id, COUNT(*), "
                     "SUM(CASE WHEN price IS NULL THEN 1 ELSE 0 END) "
                     "FROM price_history GROUP BY store_id"):
    print(f"  {r[0]:10} total={r[1]:<7} con price NULL={r[2]}")

print("\n=== 3. fechas distintas en el historial ===")
fechas = [r[0] for r in con.execute("SELECT DISTINCT date FROM price_history ORDER BY date")]
print(f"  {len(fechas)} fechas: {fechas}")

print("\n=== 4. dos productos distintos devuelven historiales distintos? ===")
eans = [r[0] for r in con.execute(
    "SELECT ean FROM store_prices WHERE available=1 AND price IS NOT NULL "
    "GROUP BY ean HAVING COUNT(*) >= 3 LIMIT 2").fetchall()]
print(f"  EANs a comparar: {eans}")
for ean in eans:
    h = get(f"/api/history/{ean}")
    fechas_h = [d["date"] for d in h]
    supers = set()
    for d in h:
        supers |= set(d.get("prices", {}).keys())
    print(f"    {ean}: {len(h)} fechas, supers={sorted(supers)}")
    if h:
        print(f"       ultimo punto: {json.dumps(h[-1], ensure_ascii=False)[:200]}")

print("\n=== 5. links por super (lo que arma la tabla de Ver mas) ===")
for ean in eans:
    l = get(f"/api/product_links/{ean}")
    print(f"    {ean}: {sorted(l.keys())}")
    for sid, info in l.items():
        print(f"       {sid:10} price={info.get('price')} stock={info.get('available')} "
              f"link={'SI' if info.get('link') else 'NO'}")

print("\n=== 6. por que a veces hay 2, 3 o 4 supers en Ver mas ===")
con2 = sqlite3.connect(DB)
n_total = con2.execute("SELECT COUNT(DISTINCT ean) FROM store_prices").fetchone()[0]
dist = con2.execute("""
    SELECT n, COUNT(*) FROM (
        SELECT ean, COUNT(*) AS n FROM store_prices
        WHERE price IS NOT NULL AND available = 1
        GROUP BY ean) GROUP BY n ORDER BY n""").fetchall()
print(f"  {n_total} EAN en total")
for n, k in dist:
    print(f"    productos con {n} super(es) con precio y stock: {k}")
con.close()
con2.close()
