# -*- coding: utf-8 -*-
r"""Con el total real del header, ¿como se parte C:3 de forma confiable?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def total(fqs):
    """Total real desde el header resources. None si falla."""
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        r.read()
        res = r.headers.get("resources")
        if res and "/" in res:
            return int(res.split("/")[-1])
        return None
    except Exception:
        return None


print("=== totales REALES (header resources) ===")
for nombre, fqs in [
    ("C:3 sin filtro", ["C:3"]),
    ("P: 0.01-500", ["C:3", "P:[0.01 TO 500]"]),
    ("P: 500-1000", ["C:3", "P:[500 TO 1000]"]),
    ("P: 1000-2000", ["C:3", "P:[1000 TO 2000]"]),
    ("P: 2000-5000", ["C:3", "P:[2000 TO 5000]"]),
    ("C:222 Livianas", ["C:222"]),
    ("C:223 Pesadas", ["C:223"]),
    ("C:224 Empaquetadas", ["C:224"]),
    ("C:225 Hoja", ["C:225"]),
    ("C:226 Procesadas", ["C:226"]),
    ("C:227 Secas", ["C:227"]),
    ("C:48 Frutas", ["C:48"]),
    ("C:221 Frutas Sueltas", ["C:221"]),
]:
    print(f"  {nombre:24} -> {total(fqs)}")

print()
print("=== ¿C:3 se puede bajar completo con paginacion? ===")
print("   (el tope observado fue _from=2550)")
for desde in [2400, 2450, 2500, 2550, 2600, 3000, 4000, 4918]:
    q = [f"_from={desde}", f"_to={desde + 49}", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
        print(f"   _from={desde:<6} -> {len(docs)} productos")
    except urllib.error.HTTPError as e:
        print(f"   _from={desde:<6} -> HTTP {e.code}")
