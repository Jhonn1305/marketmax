# -*- coding: utf-8 -*-
r"""¿Paginando con orden se alcanzan los 4918 de C:3?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

OBJETIVOS = {
    "16015": "Tomate Redondo", "34687": "Pimiento Verde",
    "35088": "Pimiento Rojo", "1372623": "Pepino Mini",
    "170146": "Tomate Perita", "170147": "Tomate Cherry",
    "170152": "Zapallito Redondo", "74277": "Pepino",
    "23210315003": "Tomate Redondo Por Kg",
}


def pagina(desde, orden, tope=50):
    q = [f"_from={desde}", f"_to={desde + tope - 1}", "sc=" + CANAL, "O=" + orden,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=40)
        return json.loads(r.read()), r.headers.get("resources")
    except urllib.error.HTTPError:
        return None, None
    except Exception:
        return None, None


for orden in ["OrderByPriceASC", "OrderByPriceDESC", "OrderByNameASC"]:
    vistos = {}
    total_hdr = None
    primero = None
    for desde in range(0, 5200, 50):
        docs, res = pagina(desde, orden)
        if docs is None:
            print(f"  {orden}: corte en _from={desde}")
            break
        if res:
            total_hdr = res
        if not docs:
            print(f"  {orden}: pagina vacia en _from={desde}")
            break
        for d in docs:
            vistos[str(d["productId"])] = d.get("productName")
            if primero is None:
                primero = d.get("productName")
    print(f"\n{orden}: total_hdr={total_hdr} | unicos={len(vistos)}")
    falt = [n for p, n in OBJETIVOS.items() if p not in vistos]
    print(f"   objetivos encontrados: {len(OBJETIVOS) - len(falt)}/{len(OBJETIVOS)}")
    if falt:
        print(f"   faltan: {falt}")
