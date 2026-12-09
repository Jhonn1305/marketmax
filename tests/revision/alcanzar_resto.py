# -*- coding: utf-8 -*-
r"""¿Hay forma de alcanzar los 2.368 productos que quedan tras el tope 2550?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def probar(etiqueta, extra, desde=2500, to=49):
    q = [f"_from={desde}", f"_to={desde + to}", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    q += extra
    url = CS + "?" + "&".join(q)
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        docs = json.loads(r.read())
        tot = r.headers.get("resources", "?").split("/")[-1]
        print(f"  {etiqueta:34} -> {len(docs):3} productos (total={tot})")
        return docs
    except urllib.error.HTTPError as e:
        print(f"  {etiqueta:34} -> HTTP {e.code}")
    except Exception as e:
        print(f"  {etiqueta:34} -> ERR {e}")
    return None


print("=== ¿Se puede llegar pasando _from=2550? ===")
probar("orden por precio asc", ["O=OrderByPriceASC"], 2500)
probar("orden por precio desc", ["O=OrderByPriceDESC"], 2500)
probar("orden por nombre", ["O=OrderByNameASC"], 2500)
probar("orden por score", ["O=OrderByScoreDESC"], 2500)
probar("orden por release", ["O=OrderByReleaseDateDESC"], 2500)

print()
print("=== ¿Y con page en vez de _from/_to? ===")
for page in [1, 50, 51, 55, 60, 99, 100, 101]:
    url = (CS + "?fq=" + urllib.parse.quote("C:3", safe="") +
           f"&sc={CANAL}&page={page}")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
        print(f"  page={page:<5} -> {len(docs)} productos")
    except urllib.error.HTTPError as e:
        print(f"  page={page:<5} -> HTTP {e.code}")

print()
print("=== ¿Un rango de _from mas alto con _to menor? ===")
for d, t in [(2500, 2500), (2500, 2510), (2600, 2600), (3000, 3000), (4000, 4000)]:
    q = [f"_from={d}", f"_to={t}", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
        print(f"  _from={d} _to={t} -> {len(docs)} productos")
    except urllib.error.HTTPError as e:
        print(f"  _from={d} _to={t} -> HTTP {e.code}")
