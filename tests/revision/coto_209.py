# -*- coding: utf-8 -*-
r"""¿COTO usa storeId 200 o 209? Probar ambos y ver cual da stock real."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.coto.com.ar"
BASE = "/sitios/cdigi/browse"

print("=== 1) el catalogo guardado: que storeId uso? ===")
from collections import Counter
ids = Counter()
for i, linea in enumerate(open("D:/Escritorio/MARKETMAX/COTO/coto_catalogo_v1.jsonl",
                               encoding="utf-8")):
    if i > 5000:
        break
    d = json.loads(linea)
    rid = d.get("record_id") or ""
    if "-" in rid:
        ids[rid.split("-")[-1]] += 1
print(f"   storeIds en record_id: {dict(ids)}")

print()
print("=== 2) ¿la consulta cambia con 200 vs 209? ===")


def consultar(store_id, desde=0):
    url = (f"https://{HOST}{BASE}?_dyncharsrc=cat000000"
           f"&product.sDisp_{store_id}=S&format=json&_from={desde}&_to={desde + 4}")
    h = dict(UA)
    h["Accept"] = "application/json"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25)
        c = r.read()
        return c
    except Exception as e:
        return f"ERR {getattr(e,'code',e)}".encode()


for sid in ["200", "209"]:
    c = consultar(sid)
    print(f"   storeId {sid}: {len(c):,} bytes")
    # buscar el nombre de la sucursal en la respuesta
    for clave in [b"MENDOZA", b"Per\xc3\xba", b"Pellegrini", b"CENTRO"]:
        if clave in c:
            print(f"      contiene {clave}")

print()
print("=== 3) ¿la respuesta trae el nombre de la sucursal? ===")
c = consultar("209")
try:
    d = json.loads(c)
    if isinstance(d, dict):
        print(f"   claves: {sorted(d.keys())[:15]}")
except Exception:
    txt = c.decode("utf-8", "replace")
    for m in re.finditer(r"(Mendoza|sucursal|tienda)[^\"]{0,60}", txt, re.I):
        print(f"   {m.group(0)[:80]}")
        break

print()
print("=== 4) ¿COTO publica un endpoint de sucursales con IDs? ===")
# Buscar en el HTML de coto.com.ar
try:
    html = urllib.request.urlopen(
        urllib.request.Request(f"https://{HOST}/", headers=UA),
        timeout=30).read().decode("utf-8", "replace")
    print(f"   home: {len(html):,} bytes")
    for b in ["209", "CENTRO COMERCIAL", "Perú", "sucursal"]:
        print(f"      '{b}': {html.count(b)}")
    # buscar config de tienda
    for m in re.finditer(r'"(storeId|sucursalId|tiendaId)"\s*:\s*"?(\w+)"?', html):
        print(f"      {m.group(0)}")
except Exception as e:
    print(f"   ERR {e}")
