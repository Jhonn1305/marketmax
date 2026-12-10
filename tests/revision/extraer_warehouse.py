# -*- coding: utf-8 -*-
r"""Las 36 sucursales con su warehouseId, courierId y dockId."""
import base64
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG
H["Content-Type"] = "application/json"

url = "https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?sc=34"
cuerpo = {
    "country": "ARG",
    "geoCoordinates": ["-68.8347960000000", "-32.9393590000000"],
    "items": [{"id": "253158", "quantity": 1,
               "seller": "jumboargentinav171sarmientoyalen"}],
}
d = json.loads(urllib.request.urlopen(urllib.request.Request(
    url, data=json.dumps(cuerpo).encode(), headers=H, method="POST"),
    timeout=30).read())

li = (d.get("logisticsInfo") or [{}])[0]
sucursales = []
for sla in (li.get("slas") or []):
    nombre = str(sla.get("name") or "")
    if "Retiro" not in nombre:
        continue
    for did in (sla.get("deliveryIds") or []):
        sucursales.append({
            "nombre": nombre.replace("Retiro en Tienda - ", "").strip(),
            "courierId": did.get("courierId"),
            "warehouseId": did.get("warehouseId"),
            "dockId": did.get("dockId"),
            "courierName": did.get("courierName"),
        })

print(f"{len(sucursales)} sucursales de retiro con nombre")
print()
print(f"{'NOMBRE':48} {'WH':>6} {'COURIER':>12} DOCK")
print("-" * 100)
for s in sorted(sucursales, key=lambda x: x["nombre"]):
    print(f"{s['nombre'][:46]:48} {str(s['warehouseId']):>6} "
          f"{str(s['courierId']):>12} {s['dockId']}")

print()
print("=== ¿el warehouseId se relaciona con el seller vXXX? ===")
for s in sucursales:
    wh = str(s["warehouseId"] or "")
    m = re.search(r"(\d+)$", wh)
    if m:
        n = m.group(1)
        # v171 -> warehouse 9171 (1 + 171?)
        print(f"   {s['nombre'][:40]:42} wh={wh:>6} "
              f"codigo={n} seller_esperado=v{n}?")

json.dump(sucursales, open(
    "D:/Escritorio/MARKETMAX/tests/revision/_sucursales_wh.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("guardado en _sucursales_wh.json")
