"""Muestra el desglose de ahorro que devuelve el endpoint del carrito."""
import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

EANS = ["7500435204026", "7798184583022"]
cuerpo = {"items": [{"ean": e, "cantidad": 1} for e in EANS]}
req = urllib.request.Request(
    "http://127.0.0.1:3000/api/cart/calcular",
    data=json.dumps(cuerpo).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
with urllib.request.urlopen(req, timeout=20) as r:
    d = json.load(r)

for it in d["detalle"]:
    print(f"EAN {it['ean']}  x{it['cantidad']}")
    if it.get("sin_datos"):
        print("  (sin precios con stock)")
        continue
    print(f"  compra en       : {it['unidad_compra']}  ${it['precio_compra']:,.2f}")
    print(f"  mas barato      : {it['unidad_barata']}  ${it['precio_barato']:,.2f}")
    if it["unidad_cara"]:
        print(f"  mas caro        : {it['unidad_cara']}  ${it['precio_caro']:,.2f}")
    print(f"  AHORRA vs caro  : ${it['ahorro']:,.2f}")
    print(f"  de eso, por dto : ${it['ahorro_dto']:,.2f}  ({it['dto_texto'] or 'sin dto'})")
    print("  todas las opciones:")
    for o in it["opciones"]:
        print(f"      {o['sid']:<10} ${o['precio']:>10,.2f}   "
              f"lista ${o['lista']:>10,.2f}   {o['texto_dto'] or ''}")
    print()

print("=" * 52)
print(f"  Total del carrito : ${d['total']:>12,.2f}")
print(f"  AHORRO            : ${d['ahorro']:>12,.2f}  ({d['ahorro_pct']}%)")
print(f"    por descuento   : ${d['ahorro_dto']:>12,.2f}")
print(f"  Total optimo      : ${d['total_optimo']:>12,.2f}")
print(f"  Ahorro potencial  : ${d['ahorro_potencial']:>12,.2f}")
