"""Sonda 8: por que slim() suelto da 3465 y el scraper completo guarda 1887.

Diferencias posibles:
  1. el scraper pasa por `regiones()` y arma un `vtex_segment` con cookies
  2. usa otro `sc`
  3. el orden de las consultas cambia el contexto (carrito/segmento)
  4. hay estado en la sesion TLS

Se ejecuta la MISMA consulta con y sin el segmento de Mendoza, en el mismo
proceso, para aislar cual de las dos cosas da 1887.
"""
import json
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\CARREFOUR")
sys.path.insert(0, r"D:\Escritorio\MARKETMAX")

import Carrefour as C            # noqa: E402
from utils.http_rapido import Sesion  # noqa: E402

EAN = "7613287529497"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"


def leer(texto, etiqueta):
    if not texto:
        print(f"  {etiqueta:<40} sin respuesta")
        return
    try:
        d = json.loads(texto)
    except ValueError:
        print(f"  {etiqueta:<40} no parsea")
        return
    if not d:
        print(f"  {etiqueta:<40} 0 productos")
        return
    for it in d[0]["items"]:
        for sl in it["sellers"]:
            if str(sl.get("sellerId")) != "1":
                continue
            co = sl["commertialOffer"]
            print(f"  {etiqueta:<40} Price={co.get('Price'):>9} "
                  f"List={co.get('ListPrice'):>9}")
            return


print("=" * 78)
print("1) LA URL QUE ARMA EL SCRAPER")
print("=" * 78)
ruta = C._url([f"alternateIds_Ean:{EAN}"], 0, 49)
print(f"  {ruta}")
print(f"  tiene regionId: {'regionId' in ruta}")
print(f"  sc: {C.SC}")

print("\n" + "=" * 78)
print("2) CON LA SESION DEL SCRAPER (como corre en el barrido)")
print("=" * 78)
# el scraper usa `pedir_varios` con los headers H
s = Sesion(C.HOST, headers=C.H, timeout=60, verboso=False)
texto = s.texto(ruta)
leer(texto, "sesion del scraper")
print(f"  headers del scraper: {list(C.H.keys())}")

# que devuelve el contexto de la sesion: cookies seteadas
print("\n" + "=" * 78)
print("3) LO MISMO PERO SIN LOS HEADERS ESPECIALES")
print("=" * 78)
s2 = Sesion(C.HOST, headers={"User-Agent": UA, "Accept": "application/json"},
            timeout=60, verboso=False)
leer(s2.texto(ruta), "sin headers del scraper")

print("\n" + "=" * 78)
print("4) EL SEGMENTO DE MENDOZA (lo que arma C.regiones)")
print("=" * 78)
try:
    seg = C.regiones() if hasattr(C, "regiones") else None
    print(f"  regiones() -> {type(seg).__name__}: {str(seg)[:120]}")
except Exception as e:
    print(f"  regiones() fallo: {type(e).__name__}: {e}")

# buscar la funcion que arma el segmento
for nombre in dir(C):
    if "segment" in nombre.lower() or "region" in nombre.lower():
        print(f"  C.{nombre} existe")

print("\n" + "=" * 78)
print("5) CON regionId DE MENDOZA EN LA URL")
print("=" * 78)
import urllib.parse
s3 = Sesion(C.HOST, headers={"User-Agent": UA, "Accept": "application/json"},
            timeout=60, verboso=False)
reg = s3.json("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = reg[0]["id"] if reg else ""
ruta2 = ruta + "&regionId=" + urllib.parse.quote(rid, safe="")
leer(s3.texto(ruta2), "catalogo + regionId")

print("\n" + "=" * 78)
print("6) CON LA COOKIE vtex_segment (que es lo que hace la web)")
print("=" * 78)
import base64
seg_cookie = base64.b64encode(json.dumps({
    "campaigns": None, "channel": "1", "priceTables": None,
    "regionId": rid, "utmi_campaign": None,
    "currencyCode": "ARS", "countryCode": "AR",
    "cultureInfo": "es-AR", "channelPrivacy": "public",
}).encode()).decode()
s4 = Sesion(C.HOST, headers={"User-Agent": UA, "Accept": "application/json",
                             "Cookie": "vtex_segment=" + seg_cookie},
            timeout=60, verboso=False)
leer(s4.texto(ruta), "catalogo + cookie vtex_segment")

for x in (s, s2, s3, s4):
    x.cerrar()
