"""¿La vista de diferencias filtra bien? Medido contra el servidor real."""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:3000"


def get(ruta):
    with urllib.request.urlopen(BASE + ruta, timeout=30) as r:
        return json.load(r)


print("=== /api/products?vista=diff ===")
d = get("/api/products?vista=diff&limit=200")
rows = d.get("rows") or []
print("  total:", d.get("total"), " filas:", len(rows))
multi = 0
iguales = 0
distintos = 0
for r in rows:
    p = {k: v for k, v in (r.get("prices") or {}).items()
         if v.get("available") == 1 and v.get("price")}
    if len(p) >= 2:
        multi += 1
        vals = [v["price"] for v in p.values()]
        if min(vals) == max(vals):
            iguales += 1
        else:
            distintos += 1
print(f"  con 2+ supers: {multi}   precios distintos: {distintos}   IGUALES: {iguales}")
print("\n  primeras 5:")
for r in rows[:5]:
    p = {k: v["price"] for k, v in (r.get("prices") or {}).items()
         if v.get("available") == 1}
    print("   ", r.get("ean"), {k: round(v) for k, v in p.items()}, "dif=", r.get("dif"))

print("\n=== el paquete (lo que ve mamá) ===")
html = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html").read_text(
    encoding="utf-8", errors="replace")
import re  # noqa: E402

m = re.search(r'<script type="application/json" id="mm-datos">(.*?)</script>', html, re.S)
dat = json.loads(m.group(1))
precios = dat.get("precios") or {}
uno = iguales_pkg = distintos_pkg = 0
for ean, p in precios.items():
    act = {k: v for k, v in p.items() if v.get("available") == 1 and v.get("price")}
    if len(act) < 2:
        uno += 1
        continue
    vals = [v["price"] for v in act.values()]
    if min(vals) == max(vals):
        iguales_pkg += 1
    else:
        distintos_pkg += 1
print(f"  1 solo super: {uno:,}")
print(f"  2+ supers con precio IGUAL: {iguales_pkg:,}")
print(f"  2+ supers con precio DISTINTO: {distintos_pkg:,}")
