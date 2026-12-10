# -*- coding: utf-8 -*-
r"""El selector de sucursal del navegador: que endpoint consulta y con que sesion."""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
HOST = "www.vea.com.ar"
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG

print("=== 1) listado de sellers/pickups por localidad ===")
PRUEBAS = [
    ("/api/checkout/pub/regions/?country=ARG&postalCode=5501", H),
    ("/api/checkout/pub/regions?country=ARG&postalCode=5501&sc=34", H),
    ("/api/logistics-pvt/pickuppoints/?page=1&pageSize=50", H),
    ("/api/logistics/pvt/configuration/pickuppoints?page=1&pageSize=50", H),
    ("/api/checkout/pub/orderForm", H),
]
for ruta, hdr in PRUEBAS:
    url = f"https://{HOST}{ruta}"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25)
        c = r.read()
        print(f"   {ruta[:58]:60} {r.getcode()} {len(c):,}B")
        if 0 < len(c) < 3000:
            print(f"      {c.decode('utf-8','replace')[:400]}")
    except Exception as e:
        print(f"   {ruta[:58]:60} {getattr(e,'code','ERR')}")

print()
print("=== 2) ¿el orderForm trae los pickup points cercanos al CP? ===")
try:
    r = urllib.request.urlopen(urllib.request.Request(
        f"https://{HOST}/api/checkout/pub/orderForm", headers=H), timeout=25)
    d = json.loads(r.read())
    print(f"   claves: {sorted(d.keys())[:14]}")
    for k in ("shippingData", "storePreferencesData", "clientProfileData",
              "salesChannel", "orderFormId"):
        if k in d:
            print(f"   {k}: {json.dumps(d[k], ensure_ascii=False)[:200]}")
except Exception as e:
    print(f"   ERR {e}")

print()
print("=== 3) Probar si el regionId acepta varios storeId en un string ===")
import base64
# El primero que devolvio /api/segments tenia 15 sucursales separadas por ';'
seg = urllib.request.urlopen(urllib.request.Request(
    f"https://{HOST}/api/segments?country=ARG&postalCode=5501", headers=UA),
    timeout=30).read()
d = json.loads(seg)
rid = (d.get("segment") or d).get("regionId", "")
print(f"   regionId multi-sucursal: {rid[:60]}...")
dec = base64.b64decode(rid).decode()
print(f"   decodificado: {len(dec)} chars, {dec.count(';')+1} sucursales")
print(f"   primeras: {dec.split(';')[:3]}")
print()
print("   => Si el regionId acepta LISTAS con ';', se pueden juntar varias")
print("      sucursales en un solo string. Hay que conseguir los storeId.")
