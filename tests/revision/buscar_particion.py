# -*- coding: utf-8 -*-
r"""¿Que otra dimension sirve para partir C:3 en pedazos descargables?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def total(fqs):
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
        return len(docs) if len(docs) < 1 else None, docs
    except Exception as e:
        return None, str(e)


print("=== candidatos de particion para C:3 ===")
pruebas = [
    ("sin filtro", ["C:3"]),
    ("P: 0-500", ["C:3", "P:[0.01 TO 500]"]),
    ("P: 1000-2000", ["C:3", "P:[1000 TO 2000]"]),
    ("por marca Carrefour", ["C:3", "B:VERDULERIA PROPIA"]),
    ("B: FINCA EL SAUCE", ["C:3", "B:FINCA EL SAUCE"]),
    ("categoria nivel3 Livianas", ["C:222"]),
    ("categoria nivel3 Pesadas", ["C:223"]),
    ("categoria nivel3 Hoja", ["C:225"]),
    ("categoria nivel3 Empaquetadas", ["C:224"]),
    ("por seller", ["C:3", "sellerIds:1"]),
    ("Id", ["C:3", "id:0 TO 100000"]),
]

for nombre, fqs in pruebas:
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        r.read()
        tot = r.headers.get("resources/total") or r.headers.get("Resources-Total")
        print(f"  {nombre:32} -> total_hdr={tot}")
    except urllib.error.HTTPError as e:
        print(f"  {nombre:32} -> HTTP {e.code}")
    except Exception as e:
        print(f"  {nombre:32} -> ERR {e}")

print()
print("=== ¿la API expone total via otro endpoint? ===")
for url in [
    CS + "?fq=" + urllib.parse.quote("C:3", safe="") + "&_from=0&_to=0&sc=" + CANAL,
]:
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    r = urllib.request.urlopen(req, timeout=30)
    r.read()
    print("  headers con 'total' o 'resources':")
    for k, v in r.headers.items():
        if "total" in k.lower() or "resource" in k.lower() or "range" in k.lower():
            print(f"     {k}: {v}")
