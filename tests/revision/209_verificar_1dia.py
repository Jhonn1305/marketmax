"""Verifica que '1 dia' compare HOY contra AYER y no hoy contra hoy."""
import json
import sqlite3
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")


def pedir(dias, limit=20):
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode({"vista": "caida", "dias": dias,
                                     "limit": limit}))
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


d = pedir(1, 6)
print("=== caidas de 1 dia ===")
for f in d["rows"][:6]:
    ean = f["ean"]
    hist = db.execute(
        "SELECT date, store_id, price FROM price_history WHERE ean=? "
        "ORDER BY date DESC LIMIT 3", (ean,)).fetchall()
    ayer = [h for h in hist if h[0] == "2026-12-06"]
    hoy = [h for h in hist if h[0] == "2026-12-07"]
    calc = None
    for a in ayer:
        for h in hoy:
            if a[1] == h[1] and a[2] and a[2] > h[2]:
                c = 1 - h[2] / a[2]
                if calc is None or c > calc:
                    calc = c
    print(f"  {f['name'][:34]:<36} api={round(f['caida']*100,1):>5}%  "
          f"ayer->hoy={round(calc*100,1) if calc else None}%")

print()
print("=== control: si '1 dia' incluyera hoy, la caida seria 0 ===")
print("  (el maximo incluiria el precio de hoy, asi que maxp = precio actual)")
print(f"  total de 1 dia: {d.get('total')}  -> si fuera 0 el bug estaria")
