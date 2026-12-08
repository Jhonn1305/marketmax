"""Por que el carrito dice 'cuesta lo mismo en todos los supermercados'."""
import json
import sqlite3
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

EANS = ["7500435204026", "7798184583022"]
NOMBRES = {"7500435204026": "Maquina Afeitar Venus",
           "7798184583022": "Limpiador Multimax"}

print("=== precios por super (solo con stock y precio) ===")
for ean in EANS:
    print(f"\n{NOMBRES[ean]}  (EAN {ean})")
    filas = db.execute(
        "SELECT store_id, price, discount, available FROM store_prices "
        "WHERE ean=? ORDER BY store_id", (ean,)).fetchall()
    for sid, p, d, av in filas:
        marca = "" if (av == 1 and p is not None) else "  <-- sin stock/precio"
        print(f"   {sid:<10} {str(p):>10}  dto={d}{marca}")

print("\n=== que super tiene LOS DOS ===")
for sid, in db.execute("SELECT id FROM stores WHERE activo=1 ORDER BY orden"):
    n = db.execute(
        "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND ean IN (?,?) "
        "AND price IS NOT NULL AND available=1", (sid, *EANS)).fetchone()[0]
    print(f"   {sid:<10} {n} de {len(EANS)} disponibles")

print("\n=== llamada real al endpoint ===")
cuerpo = {"items": [{"ean": e, "cantidad": 1} for e in EANS],
          "incluir_variaciones": False}
req = urllib.request.Request(
    "http://127.0.0.1:3000/api/cart/calcular",
    data=json.dumps(cuerpo).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
with urllib.request.urlopen(req, timeout=20) as r:
    d = json.load(r)
print("  totals    :", d.get("totals"))
print("  ahorro    :", d.get("ahorro"))
print("  ahorro_pct:", d.get("ahorro_pct"))
print("  descuentos:", d.get("descuentos"))
print("  claves    :", sorted(d.keys()))
