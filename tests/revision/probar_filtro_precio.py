# -*- coding: utf-8 -*-
r"""¿El fq=P: se evalua en pesos o en centavos? ¿Por que se pierden 4?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
OBJETIVO = "23210315008"   # Tomate Redondo, $3.290 en la web


def pedir(fqs, tope=50):
    q = ["_from=0", f"_to={tope - 1}", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        return [{"_e": str(e)}]


def tiene(docs, refid):
    for d in docs:
        if "_e" in d:
            continue
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId" and r["Value"] == refid:
                    return True
    return False


print("Tomate Redondo, precio web $3290")
print("=== ¿Que rango de P: lo contiene? ===")
for lo, hi in [(3000, 3500), (3090, 3490), (329000, 329900), (300000, 350000),
               (0, 4000), (0, 400000), (300, 350), (3290, 3290)]:
    docs = pedir(["C:3", f"P:[{lo} TO {hi}]"])
    est = docs[0].get("_e") if docs and "_e" in docs[0] else f"{len(docs)} productos"
    print(f"   P:[{lo} TO {hi}] -> {est:20} {'CONTIENE' if tiene(docs, OBJETIVO) else ''}")

print()
print("=== ¿Y con el precio real de la API (Price=3290)? ===")
docs = pedir(["C:3", "P:[0 TO 4000]"])
for d in docs:
    for it in d.get("items", []):
        for r in it.get("referenceId") or []:
            if r.get("Key") == "RefId" and r["Value"] == OBJETIVO:
                o = it["sellers"][0]["commertialOffer"]
                print(f"   encontrado: name={d['productName']!r}")
                print(f"   Price={o.get('Price')} ListPrice={o.get('ListPrice')} "
                      f"unitMultiplier={it.get('unitMultiplier')}")
                print(f"   Price*mult = {o.get('Price') * it.get('unitMultiplier')}")
