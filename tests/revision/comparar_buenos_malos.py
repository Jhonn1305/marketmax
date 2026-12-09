# -*- coding: utf-8 -*-
r"""Comparar un producto que SI entra al filtro P: con uno que NO."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

MALOS = ["23210315008", "23210349001", "23210346001", "23210466001"]
BUENOS = ["23210314001", "23210317001", "23210320001", "23210306001"]


def traer(fqs, tope=100):
    q = ["_from=0", f"_to={tope - 1}", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        return [{"_e": str(e)}]


def ficha(refid):
    """Datos completos de un producto por RefId."""
    docs = traer(["alternateIds_RefId:" + refid], 1)
    if not docs or "_e" in docs[0]:
        return None
    return docs[0]


print(f"{'REFID':14} {'ESTADO':8} {'PRECIO':>8} {'MULT':>5} {'UNIDAD':12} {'PRICE*MULT':>11} {'IsAvail':8}")
print("-" * 82)
for grupo, refids in (("NO ENTRA", MALOS), ("SI ENTRA", BUENOS)):
    for refid in refids:
        p = ficha(refid)
        if not p:
            print(f"{refid:14} {grupo:8} (la API no lo devuelve)")
            continue
        it = p["items"][0]
        o = it["sellers"][0]["commertialOffer"]
        mult = it.get("unitMultiplier")
        price = o.get("Price")
        print(f"{refid:14} {grupo:8} {price:>8} {mult:>5} "
              f"{str(it.get('measurementUnit')):12} "
              f"{price * mult if price and mult else 0:>11.1f} {str(o.get('IsAvailable')):8}")

print()
print("=== ¿Aparecen con fq=P:[0 TO 999999] (sin filtro real)? ===")
docs = traer(["C:3", "P:[0 TO 999999]"], 2000)
print(f"   devolvio {len(docs)} productos")
todos = set()
for d in docs:
    if "_e" in d:
        continue
    for it in d.get("items", []):
        for r in it.get("referenceId") or []:
            if r.get("Key") == "RefId":
                todos.add(r["Value"])
for refid in MALOS + BUENOS:
    print(f"   {refid} -> {'SI' if refid in todos else 'NO'}")
