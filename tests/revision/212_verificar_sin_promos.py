"""Verifica que 'Sin promos' muestre el precio de lista correcto."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def pedir(**p):
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode(p))
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


off = pedir(q="limpiador multimax vidrios", limit=1, promos="off")
sin = pedir(q="limpiador multimax vidrios", limit=1, promos="sin")

print("=== CON promos ===")
for k, v in off["rows"][0]["prices"].items():
    if v.get("price"):
        print(f"  {k:<10} ${v['price']:>9,.2f}   dto={v.get('discount')}")
print("=== SIN promos (precio de lista) ===")
for k, v in sin["rows"][0]["prices"].items():
    if v.get("price"):
        print(f"  {k:<10} ${v['price']:>9,.2f}   dto={v.get('discount')}")

print()
print("Esperado: VEA $300 con -70% -> lista $1.000")
print(f"Ganador con promos : {off['rows'][0].get('winner')}")
print(f"Ganador sin promos : {sin['rows'][0].get('winner')}")
