# -*- coding: utf-8 -*-
r"""Extraer las 36 sucursales con su pickupPointId desde la simulacion."""
import json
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
r = urllib.request.urlopen(urllib.request.Request(
    url, data=json.dumps(cuerpo).encode(), headers=H, method="POST"), timeout=30)
d = json.loads(r.read())

print("=== estructura de la respuesta ===")
print(f"   pickupPoints (nivel raiz): {len(d.get('pickupPoints') or [])}")
pp = d.get("pickupPoints") or []
if pp:
    print(f"   ejemplo: {json.dumps(pp[0], ensure_ascii=False)[:300]}")

print()
print("=== SLAs (retiro en tienda) ===")
log = d.get("logisticsInfo") or []
sucursales = {}
for li in log:
    for sla in (li.get("slas") or []):
        psi = sla.get("pickupStoreInfo") or {}
        if not psi:
            continue
        nombre = sla.get("name") or ""
        pid = psi.get("pickupPointId") or psi.get("friendlyName") or sla.get("id")
        if nombre.startswith("Retiro"):
            sucursales[nombre] = pid

print(f"   {len(sucursales)} sucursales de retiro:")
for nombre in sorted(sucursales):
    print(f"      {nombre[:62]:64} -> {sucursales[nombre]}")

print()
print("=== detalle de un pickupStoreInfo ===")
for li in log[:1]:
    for sla in (li.get("slas") or [])[:1]:
        print(json.dumps(sla.get("pickupStoreInfo"), ensure_ascii=False, indent=1)[:600])

json.dump(sucursales, open(
    "D:/Escritorio/MARKETMAX/tests/revision/_sucursales_vea.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("guardado en _sucursales_vea.json")
