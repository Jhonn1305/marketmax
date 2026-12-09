# -*- coding: utf-8 -*-
r"""Por qué C:48 devuelve 0 y C:3 se corta en 1200."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def pedir(url):
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    r = urllib.request.urlopen(req, timeout=30)
    return r.status, r.headers, json.loads(r.read())


def probar(etiqueta, fq):
    q = ["_from=0", "_to=49", "sc=" + CANAL, "fq=" + urllib.parse.quote(fq, safe="")]
    url = CS + "?" + "&".join(q)
    try:
        st, hd, docs = pedir(url)
    except Exception as e:
        print(f"{etiqueta:38} ERROR {e}")
        return
    tot = hd.get("resources/total")
    cab = hd.get("Resources-Total") or hd.get("resources/total")
    nombres = [d.get("productName") for d in docs[:3]]
    print(f"{etiqueta:38} HTTP {st} | n={len(docs):3} | total_hdr={cab} | {nombres}")


print("=== sintaxis de fq para subcategorias ===")
for etiqueta, fq in [
    ("C:3         (padre)", "C:3"),
    ("C:/3/       (padre, lo que usa el scraper)", "C:/3/"),
    ("C:48        (Frutas)", "C:48"),
    ("C:/48/      (Frutas, scraper)", "C:/48/"),
    ("C:/48       (un slash)", "C:/48"),
    ("C:49        (Verduras)", "C:49"),
    ("C:/49/      (Verduras, scraper)", "C:/49/"),
    ("C:223       (Hortalizas Pesadas)", "C:223"),
    ("C:/223/     (Hortalizas Pesadas, scraper)", "C:/223/"),
]:
    probar(etiqueta, fq)

print()
print("=== hasta donde llega C:3 ===")
for desde in [0, 500, 1000, 1150, 1200, 1250, 2000, 3000, 7000]:
    q = [f"_from={desde}", f"_to={desde + 9}", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    try:
        st, hd, docs = pedir(CS + "?" + "&".join(q))
        print(f"  _from={desde:<6} n={len(docs):2} total={hd.get('Resources-Total')}")
    except Exception as e:
        print(f"  _from={desde:<6} ERROR {e}")
