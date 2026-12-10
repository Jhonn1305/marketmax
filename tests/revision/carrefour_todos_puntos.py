# -*- coding: utf-8 -*-
r"""Carrefour: ¿por que la simulacion da 5 puntos y la web muestra 33?

Probar desde las coordenadas de cada localidad mendocina.
"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
SIM = "https://www.carrefour.com.ar/api/checkout/pub/orderForms/simulation?sc=1"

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
SKU = str(item.get("sku"))
print(f"item de prueba: sku={SKU}")

# Coordenadas de las localidades con sucursal Carrefour
LUGARES = {
    "Mendoza capital": (-32.8895, -68.8458),
    "Godoy Cruz": (-32.9278, -68.8495),
    "Guaymallén": (-32.8967, -68.8307),
    "Las Heras": (-32.8486, -68.8167),
    "Luján de Cuyo": (-33.0342, -68.8781),
    "Maipú": (-32.9800, -68.7900),
    "Tupungato": (-33.3694, -69.1347),
}


def puntos(lat, lon):
    cuerpo = {"country": "ARG", "geoCoordinates": [str(lon), str(lat)],
              "items": [{"id": SKU, "quantity": 1, "seller": "1"}]}
    h = dict(UA)
    h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            SIM, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
            timeout=30)
        d = json.loads(r.read())
        li = (d.get("logisticsInfo") or [{}])[0]
        out = []
        for sla in (li.get("slas") or []):
            psi = sla.get("pickupStoreInfo") or {}
            if not psi.get("isPickupStore"):
                continue
            addr = psi.get("address") or {}
            out.append({
                "nombre": psi.get("friendlyName"),
                "calle": addr.get("street"),
                "numero": addr.get("number"),
                "cp": addr.get("postalCode"),
                "ciudad": addr.get("city"),
                "tipo": "Express" if "Express" in str(sla.get("name")) else "Normal",
            })
        return out
    except Exception as e:
        return [{"error": str(getattr(e, "code", e))}]


todos = {}
for lugar, (lat, lon) in LUGARES.items():
    ps = puntos(lat, lon)
    normales = [p for p in ps if p.get("tipo") == "Normal"]
    print(f"\n{lugar}: {len(normales)} puntos")
    for p in normales:
        clave = (p["nombre"] or "").strip()
        todos[clave] = p
        print(f"   {clave[:44]:46} CP {p['cp']} {p['ciudad']}")

print()
print(f"=== UNION: {len(todos)} puntos distintos ===")
for n in sorted(todos):
    p = todos[n]
    print(f"   {n[:46]:48} CP {p['cp']}  {p['ciudad']}")

json.dump(list(todos.values()), open(
    "D:/Escritorio/MARKETMAX/tests/revision/_carrefour_puntos.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)
