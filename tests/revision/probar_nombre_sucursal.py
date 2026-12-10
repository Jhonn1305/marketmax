# -*- coding: utf-8 -*-
r"""¿El nombre de la sucursal sirve para consultar VEA? (el <option> lo usa)."""
import base64
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OBJ = "23210317001"
REF_MENDOZA = 6790.0
REF_OTRA = 5320.37

NOMBRE = "Vea Mendoza Godoy Cruz Perito Moreno 1481"


def probar(descripcion, cookies):
    h = dict(UA)
    h["Cookie"] = cookies
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            print(f"   {descripcion:44} sin datos")
            return
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        p = o.get("Price")
        tag = "MENDOZA" if p and abs(p - REF_MENDOZA) < 1 else "otra"
        print(f"   {descripcion:44} ${p:>10} {tag}")
    except Exception as e:
        print(f"   {descripcion:44} ERR {getattr(e,'code',e)}")


print("El <option value> es el NOMBRE. Probar si la API lo acepta:")
print()

# 1) regionId con el nombre crudo
seg = base64.b64encode(json.dumps({
    "channel": "34", "regionId": NOMBRE, "currencyCode": "ARS",
    "countryCode": "ARG"}).encode()).decode()
probar("regionId = nombre crudo", "vtex_segment=" + seg)

# 2) regionId codificado como SW#<slug del nombre>
slug = (NOMBRE.lower().replace("vea mendoza ", "").replace(" ", "")
        .replace(".", "").replace(",", ""))
slug = "".join(c for c in __import__("unicodedata").normalize("NFKD", slug)
               if not __import__("unicodedata").combining(c))
seg = base64.b64encode(json.dumps({
    "channel": "34", "regionId": "SW#jumboargentinav" + slug,
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
probar(f"regionId = SW#jumboargentinav{slug[:28]}", "vtex_segment=" + seg)

# 3) ¿el nombre va en el search index como seller?
for campo in ["sellerIds", "sellers"]:
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq={campo}:{urllib.parse.quote(NOMBRE)}&sc=34&_from=0&_to=0")
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + base64.b64encode(json.dumps({
        "channel": "34", "regionId": "SW#jumboargentinav171sarmientoyalen",
        "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        print(f"   fq={campo}:<nombre> -> {len(d)} productos")
    except Exception as e:
        print(f"   fq={campo}:<nombre> -> {getattr(e,'code',e)}")

print()
print("=== ¿el HTML que pasaste tiene algun data-* con el id? ===")
html = open("D:/Escritorio/Sucursales VEA.txt", encoding="utf-8",
            errors="replace").read()
import re
attrs = set(re.findall(r'(data-[\w-]+)\s*=', html))
print(f"   atributos data-* encontrados: {sorted(attrs) if attrs else 'ninguno'}")
print(f"   tiene 'regionId': {'regionId' in html}")
print(f"   tiene 'SW#': {'SW#' in html}")
print(f"   largo: {len(html)} chars")
print()
print("   primeras 2 lineas aparte del select:")
for l in html.splitlines():
    if l.strip() and "<option" not in l:
        print(f"      {l[:150]}")
