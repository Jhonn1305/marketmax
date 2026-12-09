# -*- coding: utf-8 -*-
r"""Barrido angosto: en que tramo EXACTO de P: aparece cada producto."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# (refid, nombre, Price)
OBJETIVOS = [
    ("23210315008", "Tomate Redondo", 3290.0),
    ("23210314001", "Tomate Perita", 6490.0),
    ("23210317001", "Tomate Cherry", 6790.0),
]


def traer(refids_objetivo, lo, hi, usar_c3=True):
    """Productos del tramo [lo,hi]; devuelve cuantos y si estan los objetivos."""
    q = ["_from=0", "_to=99", "sc=" + CANAL]
    fqs = ([f"C:3"] if usar_c3 else []) + [f"P:[{lo} TO {hi}]"]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return -1, set()
    if not isinstance(docs, list):
        return -1, set()
    vistos = set()
    for d in docs:
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId":
                    vistos.add(r["Value"])
    return len(docs), vistos & set(refids_objetivo)


objetivos = {o[0] for o in OBJETIVOS}

print("=== Barrido amplio en POTENCIAS de 10 (sin C:3, solo P:) ===")
for exp in range(0, 8):
    lo, hi = 10 ** exp, 10 ** (exp + 1)
    n, hay = traer(objetivos, lo, hi, usar_c3=False)
    print(f"  P:[{lo} TO {hi}] -> {n if n >= 0 else 'ERR'} productos, objetivos={hay}")

print()
print("=== Barrido amplio CON C:3 ===")
for exp in range(0, 8):
    lo, hi = 10 ** exp, 10 ** (exp + 1)
    n, hay = traer(objetivos, lo, hi, usar_c3=True)
    print(f"  C:3 + P:[{lo} TO {hi}] -> {n if n >= 0 else 'ERR'} productos, objetivos={hay}")

print()
print("=== ¿Aparecen SIN C:3 en absoluto? ===")
for refid, nombre, price in OBJETIVOS:
    q = ["_from=0", "_to=0", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    if not d:
        print(f"  {nombre}: la API no lo trae por RefId")
        continue
    p = d[0]
    cats = p.get("categories", [])
    o = p["items"][0]["sellers"][0]["commertialOffer"]
    print(f"  {nombre}: Price={o.get('Price')} categorias={cats[:2]}")
