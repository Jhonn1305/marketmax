"""Donde estan los 5989 sin EAN? Se busca por categoria.

La muestra general dio 0 sin EAN, asi que estan concentrados. Sospecha:
Gift Cards, servicios, y venta por kilo (que a veces no trae EAN).
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
TREE = "/api/catalog_system/pub/category/tree/3"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
H = {"User-Agent": UA, "Accept": "application/json", "Cookie": f"vtex_segment={seg}"}


def get(ruta):
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


def sin_ean_en(cid, nombre, max_pag=6):
    """Cuenta sin EAN en las primeras N paginas de una categoria."""
    total = sin = revisados = 0
    ejemplos = []
    for desde in range(0, max_pag * 50, 50):
        try:
            d = get(f"{CS}?sc=1&_from={desde}&_to={desde + 49}&fq="
                    + urllib.parse.quote(f"C:{cid}", safe=":[]") + "&fq="
                    + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
        except Exception:
            break
        if not d:
            break
        for p in d:
            revisados += 1
            tiene = any((i.get("ean") or "").strip().isdigit()
                        and 8 <= len((i.get("ean") or "").strip()) <= 14
                        for i in p.get("items") or [])
            if not tiene:
                sin += 1
                if len(ejemplos) < 3:
                    ejemplos.append(str(p.get("productName"))[:44])
    return revisados, sin, ejemplos


if __name__ == "__main__":
    arbol = get(TREE) or []
    print(f"{'categoria':32} {'revisados':>10} {'sin EAN':>8}  ejemplos")
    print("-" * 95)
    total_r = total_s = 0
    for n in arbol:
        cid, nombre = n.get("id"), n.get("name")
        if not cid or str(nombre).lower().startswith("test"):
            continue
        r, s, ej = sin_ean_en(cid, nombre)
        total_r += r
        total_s += s
        marca = " <-- TODOS" if r and s == r else ""
        print(f"{str(nombre)[:32]:32} {r:>10} {s:>8}  {ej}{marca}")
    print(f"\nTOTAL revisados={total_r} sin_ean={total_s} "
          f"({100 * total_s / max(total_r, 1):.1f}%)")
