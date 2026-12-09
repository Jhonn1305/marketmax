# -*- coding: utf-8 -*-
r"""¿El indice P: se actualiza si consulto el producto? ¿o es persistente?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
OBJ = "23210315008"


def donde_aparece(lo, hi):
    q = ["_from=0", "_to=49", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="")
          for f in ["C:3", f"P:[{lo} TO {hi}]"]]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return None
    for d in docs:
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId" and r["Value"] == OBJ:
                    return True
    return False


print("=== ¿Cuantos productos hay en cada tramo bajo 500? (el cajon de sastre) ===")
for lo in range(0, 1000, 100):
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="")
          for f in ["C:3", f"P:[{lo} TO {lo + 100}]"]]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        r.read()
        tot = r.headers.get("resources/total") or r.headers.get("Resources-Total")
    except Exception as e:
        tot = f"ERR {e}"
    print(f"   P:[{lo} TO {lo + 100}] total={tot}")

print()
print("=== ¿Cuantos productos de C:3 tienen Price < 500? (los que caen en el cajon) ===")
q = ["_from=0", "_to=49", "sc=" + CANAL]
q += ["fq=" + urllib.parse.quote(f, safe="") for f in ["C:3", "P:[0 TO 500]"]]
req = urllib.request.Request(CS + "?" + "&".join(q), headers={
    "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
print(f"   primeros 50 del tramo [0,500]:")
for d in docs[:10]:
    for it in d.get("items", []):
        o = it["sellers"][0]["commertialOffer"]
        print(f"      Price={o.get('Price'):>10} FullSelling={o.get('FullSellingPrice'):>8} "
              f"mult={it.get('unitMultiplier'):>4} {d['productName'][:36]}")
        break
