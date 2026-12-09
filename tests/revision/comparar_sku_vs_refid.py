# -*- coding: utf-8 -*-
r"""¿RefId o SKU de la web? Cual es unico de verdad."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# Los SKU que el usuario copio de la web
SKUS = {
    "23210314001": "Tomate Perita Por Kg",
    "23210317001": "Tomate Cherry Por Kg",
    "23210320001": "Zapallito Redondo Por Kg",
    "23210315008": "Tomate Redondo",
    "23210349001": "Pimiento Verde",
    "23210306001": "Pepino Por Kg",
    "23210304001": "Chaucha Rolliza Por Kg",
    "23210346001": "Pimiento Rojo",
    "23210416001": "Tomate Cherry Racimo",
    "23210317006": "Tomate Cherry Amarillo",
    "23210466001": "Pepino Mini X Kg",
}


def por(pagina):
    url = f"https://www.vea.com.ar{pagina}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        return f"ERR {e}", None
    # el SKU de la ficha sale del JSON embebido
    i = html.find('"ean"')
    j = html.find('"referenceId"')
    return html[:0], (html, i, j)


print("=== comparar SKU de la web vs RefId de la API ===")
print(f"{'NOMBRE':30} {'SKU WEB':12} {'RefId API':12} {'coincide?':10} EAN real")
print("-" * 88)
for sku, nombre in SKUS.items():
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_RefId:" + sku, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        print(f"{nombre:30} {sku:12} ERROR {e}")
        continue
    if not d:
        print(f"{nombre:30} {sku:12} {'(la API no lo encuentra por RefId)':40}")
        continue
    p = d[0]
    item = p["items"][0]
    refs = [r["Value"] for r in (item.get("referenceId") or []) if r.get("Key") == "RefId"]
    ref = refs[0] if refs else None
    print(f"{nombre:30} {sku:12} {str(ref):12} "
          f"{'SI' if ref == sku else 'NO':10} {item.get('ean')}")

print()
print("=== ¿hay RefId repetidos dentro del catalogo scrapeado? ===")
print("   (el jsonl no guarda RefId; hay que bajar la muestra y comprobar)")
ids = []
from collections import Counter  # noqa: E402
vistos = Counter()
for pagina in range(0, 25):
    q = ["_from=%d" % (pagina * 100), "_to=%d" % (pagina * 100 + 99),
         "sc=" + CANAL, "fq=" + urllib.parse.quote("C:3", safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        break
    if not docs:
        break
    for p in docs:
        for it in p.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId":
                    vistos[r["Value"]] += 1
repetidos = {k: v for k, v in vistos.items() if v > 1}
print(f"   RefIds vistos: {len(vistos)}")
print(f"   RefIds repetidos: {len(repetidos)}")
for k, v in list(repetidos.items())[:5]:
    print(f"      {k} aparece {v} veces")
