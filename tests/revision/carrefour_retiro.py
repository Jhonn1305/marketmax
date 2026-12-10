# -*- coding: utf-8 -*-
r"""Carrefour: puntos de retiro con un itemId REAL del catalogo."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}

# Tomar un itemId real del catalogo de Carrefour
item = None
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("available") and d.get("sku"):
        item = d
        break

print(f"item de prueba: {item.get('name')!r} sku={item.get('sku')} "
      f"ean={item.get('ean')}")

SIM = "https://www.carrefour.com.ar/api/checkout/pub/orderForms/simulation?sc=1"
COORDS = ["-68.8348", "-32.9394"]
cuerpo = {"country": "ARG", "geoCoordinates": COORDS,
          "items": [{"id": str(item.get("sku")), "quantity": 1,
                     "seller": "1"}]}
h = dict(UA)
h["Content-Type"] = "application/json"

try:
    r = urllib.request.urlopen(urllib.request.Request(
        SIM, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
        timeout=30)
    d = json.loads(r.read())
    li = (d.get("logisticsInfo") or [{}])[0]
    slas = li.get("slas") or []
    print(f"\n{len(slas)} SLAs")
    retiro = []
    for s in slas:
        nombre = str(s.get("name") or "")
        print(f"   {nombre[:60]:62} price={s.get('price')}")
        if "Retiro" in nombre or "retiro" in nombre.lower():
            retiro.append(nombre)
    print(f"\n   {len(retiro)} de retiro")
except Exception as e:
    print(f"ERR {getattr(e,'code',e)}")
    try:
        print(e.read().decode()[:300])
    except Exception:
        pass
