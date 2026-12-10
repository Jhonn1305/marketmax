# -*- coding: utf-8 -*-
r"""¿Las 36 sucursales se mapean a las 8 sellers? Buscar evidencia.

1) Si varias sucursales comparten seller, sus precios deberian ser iguales.
2) Probar si hay un parametro que devuelva los pickup points con nombre.
"""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG

print("=== 1) endpoints que devuelven pickup points CON nombre ===")
PRUEBAS = [
    "/api/checkout/pub/pickupPoints?country=ARG&postalCode=5501",
    "/api/checkout/pub/pickupPoints?postalCode=5501&sc=34",
    "/api/logistics-pvt/pickuppoints/?page=1&pageSize=100&sc=34",
    "/api/logistics/pub/pickuppoints?page=1&pageSize=100",
    "/api/checkout/pub/regions/pickupPoints?country=ARG&postalCode=5501&sc=34",
    "/api/checkout/pub/orderForm/shipping/pickup",
]

for ruta in PRUEBAS:
    url = f"https://www.vea.com.ar{ruta}"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=H), timeout=20)
        c = r.read()
        txt = c.decode("utf-8", "replace")
        tiene = "Mendoza" in txt or "Dalvian" in txt
        print(f"   {ruta[:60]:62} {r.getcode()} {len(c):>7,}B "
              f"{'TIENE MENDOZA' if tiene else ''}")
        if tiene:
            open("D:/Escritorio/MARKETMAX/tests/revision/_pickups.json", "wb").write(c)
            print("      >>> guardado <<<")
    except Exception as e:
        print(f"   {ruta[:60]:62} {getattr(e,'code','ERR')}")

print()
print("=== 2) ¿la simulacion de checkout devuelve pickup points? ===")
url = "https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?sc=34"
cuerpo = {
    "country": "ARG",
    "geoCoordinates": ["-68.8347960000000", "-32.9393590000000"],
    "items": [{"id": "253158", "quantity": 1,
               "seller": "jumboargentinav171sarmientoyalen"}],
}
h = dict(H)
h["Content-Type"] = "application/json"
try:
    r = urllib.request.urlopen(urllib.request.Request(
        url, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
        timeout=30)
    d = json.loads(r.read())
    print(f"   claves: {sorted(d.keys())[:12]}")
    log = d.get("logisticsInfo") or []
    for li in log[:2]:
        print(f"   itemIndex={li.get('itemIndex')} slas={len(li.get('slas') or [])}")
        for sla in (li.get("slas") or [])[:5]:
            print(f"      id={sla.get('id')!r} name={sla.get('name')!r} "
                  f"price={sla.get('price')} pickupStoreInfo={bool(sla.get('pickupStoreInfo'))}")
            psi = sla.get("pickupStoreInfo") or {}
            if psi:
                print(f"         friendlyName={psi.get('friendlyName')!r}")
except Exception as e:
    print(f"   ERR {getattr(e,'code',e)}")
