"""Sonda 16: encontrar el ID de la sucursal "MAXI San Martin 169, Mendoza".

El usuario tiene esa sucursal elegida en Carrefour. Hay que:
  1. buscar en el arbol de regiones de Mendoza cual es su id (carrefourarXXXX)
  2. ver que precio y que STOCK da el carrito para esa sucursal concreta
  3. comparar con las demas

El problema: `regions?postalCode=` devuelve un regionId con VARIAS sucursales
juntas. Hay que pedir la lista de sellers/pickups para saber cual es cual.
"""
import base64
import json
import urllib.parse

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    c = http.client.HTTPSConnection(HOST, timeout=45)
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    c.close()
    return st, b


print("=" * 78)
print("1) QUE DEVUELVE `regions` PARA EL CP 5501")
print("=" * 78)
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
reg = json.loads(b)
for r in reg:
    print(f"  regionId: {r.get('id')[:60]}...")
    print(f"  sellers ({len(r.get('sellers') or [])}):")
    for s in (r.get("sellers") or []):
        print(f"     id={s.get('id')}  name={s.get('name')}")

print("\n" + "=" * 78)
print("2) LISTA DE PUNTOS DE RETIRO (pickupPoints) EN MENDOZA")
print("=" * 78)
# la API de pickup points da los nombres y direcciones
RUTAS = [
    "/api/logistics-pvt/checkout/pub/pickuppoints/query?providerId="
    "&geoCoordinates=-32.8895;-68.8458&pageSize=50",
    "/api/checkout/pub/pickupPoints?geoCoordinates=-32.8895;-68.8458",
    "/api/catalog_system/pub/portal/pagetype/-1",
]
for ruta in RUTAS:
    st, b = pedir(ruta)
    print(f"  {ruta[:60]:<60} HTTP {st} {len(b)}b")
    if st == 200 and b.strip().startswith(("{", "[")):
        print(f"     {b[:300]}")

print("\n" + "=" * 78)
print("3) BUSCAR 'San Martin' EN EL ARBOL DE SUCURSALES")
print("=" * 78)
# el header de la web tiene un endpoint de sucursales
for ruta in ("/api/checkout/pub/regions?country=ARG&postalCode=5501&sc=1",
             "/api/logistics-api/pvt/shipping/sla/1/0",
             "/api/catalog_system/pub/saleschannel/list"):
    st, b = pedir(ruta)
    print(f"  {ruta[:58]:<58} HTTP {st} {len(b)}b")
    if "San Mart" in b or "MAXI" in b:
        i = max(b.find("San Mart"), b.find("MAXI"))
        print(f"     ...{b[max(0,i-200):i+200]}...")
