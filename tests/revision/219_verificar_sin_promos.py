"""Verifica que 'Sin promos' OCULTE los productos con descuento."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"
SUPERS = "vea,coto,jumbo,carrefour,atomo"


def pedir(**p):
    p.setdefault("limit", 200)
    p.setdefault("supers", SUPERS)
    url = BASE + "?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


def con_descuento(d):
    n = 0
    for f in d["rows"]:
        for v in f.get("prices", {}).values():
            if v and v.get("discount"):
                n += 1
                break
    return n


print(f"{'modo':<8} {'total':>8} {'filas':>6} {'filas con dto':>14}")
print("-" * 42)
res = {}
for modo in ["off", "sin", "promos"]:
    d = pedir(vista="diff", promos=modo)
    res[modo] = d
    print(f"{modo:<8} {d.get('total'):>8} {len(d['rows']):>6} "
          f"{con_descuento(d):>14}")

print()
print("=== control: 'sin' + 'promos' deben sumar ~ el total de 'off' ===")
off = res["off"]["total"]
sin = res["sin"]["total"]
prom = res["promos"]["total"]
print(f"  off={off}   sin={sin}   promos={prom}   sin+promos={sin + prom}")
print(f"  (la diferencia son productos que tienen promo en un super y no en otro)")

print()
print("=== muestra de 'sin' (no debe haber ninguna etiqueta) ===")
for f in res["sin"]["rows"][:5]:
    dtos = {k: v.get("discount") for k, v in f["prices"].items()
            if v and v.get("discount")}
    print(f"  {f['name'][:44]:<46} dto={dtos if dtos else 'ninguno'}")

print()
print("=== muestra de 'promos' (todos deben tener etiqueta) ===")
sinDto = 0
for f in res["promos"]["rows"]:
    if not any(v.get("discount") for v in f["prices"].values() if v):
        sinDto += 1
print(f"  filas sin etiqueta en modo 'promos': {sinDto} de {len(res['promos']['rows'])}")
