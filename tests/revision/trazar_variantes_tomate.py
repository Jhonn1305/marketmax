# -*- coding: utf-8 -*-
r"""¿Cual de los tres Tomate Redondo aparece segun el tramo de precio?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# Los tres tomates redondo (el del usuario es el 15008)
VARIANTES = {
    "23210315008": "Tomate Redondo (el del usuario)",
    "23210315003": "Tomate Redondo Por Kg",
    "23210315001": "Tomate Redondo Grande Por Kg",
}


def pedir(fqs, desde=0, tope=50):
    q = [f"_from={desde}", f"_to={desde + tope - 1}", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        return [{"_e": str(e)}]


def refids(docs):
    out = {}
    for d in docs:
        if "_e" in d:
            continue
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId":
                    o = it["sellers"][0]["commertialOffer"]
                    out[r["Value"]] = o.get("Price")
    return out


print("=== ¿Cuantos 'tomate redondo' hay y en que tramos? ===")
for nombre, fq in [("sin filtro", []),
                   ("P:[0 TO 500]", "P:[0 TO 500]"),
                   ("P:[900 TO 1200]", "P:[900 TO 1200]"),
                   ("P:[1200 TO 1500]", "P:[1200 TO 1500]"),
                   ("P:[3000 TO 4000]", "P:[3000 TO 4000]"),
                   ("P:[7000 TO 10000]", "P:[7000 TO 10000]")]:
    fqs = ["C:3"] + ([fq] if fq else [])
    vistos = {}
    desde = 0
    while desde < 1200:
        docs = pedir(fqs, desde, 50)
        if not docs or "_e" in docs[0]:
            break
        for k, v in refids(docs).items():
            vistos[k] = v
        if len(docs) < 50:
            break
        desde += 50
    encontrados = [f"{k}({VARIANTES[k][:18]})" for k in VARIANTES if k in vistos]
    print(f"   {nombre:18} total={len(vistos):5}  presentes={encontrados}")

print()
print("=== Precio de cada variante ===")
for refid in VARIANTES:
    docs = pedir(["alternateIds_RefId:" + refid], 0, 1)
    if not docs or "_e" in docs[0]:
        print(f"   {refid} -> la API no lo trae")
        continue
    d = docs[0]
    it = d["items"][0]
    o = it["sellers"][0]["commertialOffer"]
    print(f"   {refid}  {d['productName']!r:36} Price={o.get('Price')} "
          f"ListPrice={o.get('ListPrice')} avail={o.get('IsAvailable')}")
