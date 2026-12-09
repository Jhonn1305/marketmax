# -*- coding: utf-8 -*-
r"""¿Que magnitud usa fq=P: en VEA? Barrido fino de un producto conocido."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# Productos normales (no granel) con datos conocidos
NORMALES = ["7790645001199", "7794000008007", "7796133001011"]


def ficha(ean):
    q = ["_from=0", "_to=0", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("alternateIds_Ean:" + ean, safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return None
    return d[0] if d else None


print("=== Fichas de productos NORMALES (no granel) ===")
muestra = []
for ean in NORMALES:
    p = ficha(ean)
    if not p:
        continue
    it = p["items"][0]
    o = it["sellers"][0]["commertialOffer"]
    mult = it.get("unitMultiplier") or 1
    print(f"\n  {p['productName'][:44]!r}")
    print(f"     productId={p['productId']} unitMultiplier={mult}")
    for k in ("Price", "ListPrice", "PriceWithoutDiscount", "BasePrice",
              "Tax", "PriceValidUntil", "Installments"):
        if k in o and k != "Installments":
            print(f"     {k}={o[k]}")
    print(f"     Price*mult          = {o['Price'] * mult}")
    print(f"     ListPrice*mult      = {o['ListPrice'] * mult}")
    print(f"     ListPrice/100*mult  = {o['ListPrice'] / 100 * mult}")
    muestra.append((p, o, mult))

print()
print("=== Barrido fino: ¿en que tramo aparece cada uno? ===")
for p, o, mult in muestra:
    ref = None
    for r in (p["items"][0].get("referenceId") or []):
        if r.get("Key") == "RefId":
            ref = r["Value"]
    if not ref:
        continue
    base = o["Price"] * mult
    print(f"\n  {p['productName'][:40]!r}  (Price*mult={base:.0f})")
    hallados = []
    for k in range(0, 21):
        lo, hi = base * k / 10, base * (k + 1) / 10
        q = ["_from=0", "_to=49", "sc=" + CANAL]
        q += ["fq=" + urllib.parse.quote(f, safe="")
              for f in ["C:3", f"P:[{lo:.2f} TO {hi:.2f}]"]]
        req = urllib.request.Request(CS + "?" + "&".join(q), headers={
            "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
        try:
            docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
        except Exception:
            continue
        for d in docs:
            for it in d.get("items", []):
                for r in it.get("referenceId") or []:
                    if r.get("Key") == "RefId" and r["Value"] == ref:
                        hallados.append((lo, hi))
    if hallados:
        print(f"     aparece en {len(hallados)} tramos: "
              f"{[(round(a), round(b)) for a, b in hallados]}")
    else:
        print("     NO aparece en ningun tramo proporcional a su precio")
