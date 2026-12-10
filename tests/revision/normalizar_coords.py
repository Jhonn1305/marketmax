# -*- coding: utf-8 -*-
r"""Normalizar coordenadas y corregir localidades dudosas de Carrefour."""
import json
import re

P = "D:/Escritorio/MARKETMAX/sucursales.json"
d = json.load(open(P, encoding="utf-8"))


def normalizar_coord(v, es_lat=True):
    """El CMS pierde el punto decimal: '-328904999' -> -32.8904999."""
    if v in (None, ""):
        return None
    s = str(v).strip()
    # casos raros: '-329.032.202'
    if s.count(".") > 1:
        partes = s.split(".")
        s = partes[0] + "." + "".join(partes[1:])
    try:
        n = float(s)
    except ValueError:
        return None
    # Si el valor absoluto es mayor a 180, le falta el punto decimal.
    if abs(n) > 180:
        txt = str(abs(n)).split(".")[0]   # solo la parte entera
        # '328904999' -> 32.8904999
        n = float(txt[:2] + "." + txt[2:])
        if str(v).strip().startswith("-"):
            n = -n
    return round(n, 6)


corregidas = 0
for s in d["carrefour"]["sucursales"]:
    lat, lon = s.get("lat"), s.get("lon")
    nlat = normalizar_coord(lat, True)
    nlon = normalizar_coord(lon, False)
    if nlat != lat or nlon != lon:
        corregidas += 1
    s["lat"], s["lon"] = nlat, nlon

print(f"coordenadas normalizadas: {corregidas}")

# Beltrán 2078 está en Maipú (por la avenida Belgrano 1170 / zona)
for s in d["carrefour"]["sucursales"]:
    if s.get("direccion") == "Beltrán 2078":
        s["localidad"] = "Maipú"
        s["_nota"] = "localidad inferida por la direccion (sin CP en el CMS)"
    if s.get("direccion") == "Avenida Belgrano 1170":
        # está en Tupungato según el listado web del usuario
        s["localidad"] = "Tupungato"
        s["_nota"] = "localidad inferida del listado de la web"
    if s.get("direccion") == "Azcuénaga 51":
        s["localidad"] = "Luján de Cuyo"
        s["_nota"] = "localidad inferida del listado de la web"

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=== coordenadas despues ===")
for s in d["carrefour"]["sucursales"][:6]:
    print(f"  {str(s.get('direccion'))[:26]:28} {s.get('localidad'):16} "
          f"lat={s.get('lat')} lon={s.get('lon')}")

print()
print("=== ¿todas las coordenadas son validas? ===")
malas = [s for s in d["carrefour"]["sucursales"]
         if s.get("lat") and (s["lat"] < -40 or s["lat"] > -30)]
malas += [s for s in d["carrefour"]["sucursales"]
          if s.get("lon") and (s["lon"] < -72 or s["lon"] > -66)]
print(f"   fuera del rango de Mendoza: {len(malas)}")
for s in malas[:5]:
    print(f"      {s.get('direccion')}: {s.get('lat')},{s.get('lon')}")

print()
from collections import Counter
c = Counter(s["localidad"] for s in d["carrefour"]["sucursales"])
print("=== Carrefour por localidad (final) ===")
for k, v in c.most_common():
    print(f"   {v:>3}  {k}")
