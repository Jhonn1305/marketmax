# -*- coding: utf-8 -*-
r"""Los 8 SKU de verduleria VEA que confirmo el usuario: ¿los tenemos?"""
import json
import sqlite3
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# (nombre en la web, SKU/refId, slug, precio que muestra la web)
CASOS = [
    ("Tomate Perita Por Kg", "23210314001", "tomate-perita-por-kg-4", 6490),
    ("Tomate Cherry Por Kg", "23210317001", "tomate-cherry-por-kg-4", 6790),
    ("Zapallito Redondo Por Kg", "23210320001", "zapallito-redondo-por-kg-2", 1390),
    ("Tomate Redondo", "23210315008", "tomate-redondo-mediano-por-kg", 3290),
    ("Pimiento Verde", "23210349001", "pimiento-verde-especial-por-kg", 7590),
    ("Pepino Por Kg", "23210306001", "pepino-por-kg-2", 3590),
    ("Chaucha Rolliza Por Kg", "23210304001", "chaucha-rolliza-por-kg", 6790),
    ("Pimiento Rojo", "23210346001", "pimiento-rojo-especial-por-kg", 8990),
    ("Tomate Cherry Racimo", "23210416001", "tomate-cherry-racimo-2", 7990),
    ("Tomate Cherry Amarillo", "23210317006", "tomate-cherry-amarillo-2", 7990),
    ("Pepino Mini X Kg", "23210466001", "mini-pepino-x-kilo-finca-el-sauce", 5990),
]


def api(refid):
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=1")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        return [{"_error": str(e)}]


def precio_de(p):
    """El mismo criterio del scraper: seller 1, Price/100."""
    mejor = None
    for it in p.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) != "1":
                continue
            o = s.get("commertialOffer") or {}
            pr = o.get("Price")
            if not pr:
                continue
            cand = (o.get("IsAvailable") is True, pr / 100.0, it.get("itemId"),
                    it.get("unitMultiplier"), o.get("AvailableQuantity"))
            if mejor is None or cand[:2] > mejor[:2]:
                mejor = cand
    return mejor


con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()

print(f"{'PRODUCTO':26} {'SKU':12} {'API':4} {'EAN/refId':14} {'WEB':>8} {'NUESTRO':>9} {'BD':5}")
print("-" * 92)
ok_api = 0
ok_bd = 0
for nombre, refid, slug, precio_web in CASOS:
    d = api(refid)
    if not d or "_error" in d[0] or not any("productName" in x for x in d):
        print(f"{nombre:26} {refid:12} {'NO':4} {'-':14} {'-':>8} {'-':>9} {'NO':5}")
        continue
    ok_api += 1
    p = d[0]
    ean = None
    for it in p.get("items", []):
        ean = it.get("ean")
        break
    pr = precio_de(p)
    p_api = f"{pr[1]:.0f}" if pr else "-"
    # ¿lo tenemos en la base, por ean o por refId?
    fila = cur.execute(
        "SELECT p.ean, sp.price, sp.available FROM products p "
        "LEFT JOIN store_prices sp ON sp.ean = p.ean AND sp.store_id = 'vea' "
        "WHERE p.ean IN (?, ?)", (ean, refid)).fetchone()
    if fila:
        ok_bd += 1
        print(f"{nombre:26} {refid:12} {'SI':4} {fila[0]:14} {precio_web:>8} "
              f"{str(fila[1]):>9} {'SI':5}")
    else:
        print(f"{nombre:26} {refid:12} {'SI':4} {str(ean):14} {precio_web:>8} {'-':>9} {'NO':5}")

print("-" * 92)
print(f"Existen en la API de VEA: {ok_api}/{len(CASOS)}")
print(f"Los tenemos en la base:   {ok_bd}/{len(CASOS)}")
con.close()
