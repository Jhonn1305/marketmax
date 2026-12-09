# -*- coding: utf-8 -*-
r"""Unir varios ordenes para cubrir C:3 completo, y bisecar donde se corta."""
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
# refid -> productId, para buscar por RefId
REF_A_PID = {}


def pag(orden, desde, tope=50):
    q = [f"_from={desde}", f"_to={desde + tope - 1}", "sc=" + CANAL, "O=" + orden,
         "fq=" + urllib.parse.quote("C:3", safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=40)
        return json.loads(r.read())
    except Exception:
        return None


def limite(orden):
    """Biseccion: el _from mas alto que responde."""
    lo, hi = 0, 4918
    while lo < hi:
        mid = (lo + hi + 1) // 2
        d = pag(orden, mid - mid % 50, 1)
        if d:
            lo = mid
        else:
            hi = mid - 1
        if hi - lo <= 50:
            break
    return lo


ORDENES = ["OrderByPriceDESC", "OrderByPriceASC", "OrderByNameASC",
           "OrderByNameDESC", "OrderByScoreDESC", "OrderByScoreASC",
           "OrderByReleaseDateDESC", "OrderByBestDiscountDESC"]

print("=== limite superior de cada orden ===")
todos = {}
for o in ORDENES:
    lim = limite(o)
    print(f"  {o:26} llega hasta _from={lim}")
    for desde in range(0, lim + 50, 50):
        docs = pag(o, desde)
        if not docs:
            break
        for d in docs:
            todos[str(d["productId"])] = d
    print(f"     acumulado unico: {len(todos)}")

print()
print(f"=== union de todos los ordenes: {len(todos)} de 4918 ===")
falt = [n for p, n in OBJETIVOS.items() if p not in todos]
print(f"   objetivos: {len(OBJETIVOS) - len(falt)}/{len(OBJETIVOS)}")
if falt:
    print(f"   faltan: {falt}")
