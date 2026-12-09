# -*- coding: utf-8 -*-
r"""Por que 0/11: ¿se pierden en la paginacion? ¿o nunca se piden?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def traer(fqs, tope=2600):
    vistos = {}
    desde = 0
    while desde < tope:
        q = [f"_from={desde}", f"_to={desde + 49}", f"sc={CANAL}"]
        q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
        req = urllib.request.Request(CS + "?" + "&".join(q), headers={
            "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
        try:
            docs = json.loads(urllib.request.urlopen(req, timeout=40).read())
        except Exception:
            break
        if not docs:
            break
        for d in docs:
            vistos[d["productId"]] = d
        if len(docs) < 50:
            break
        desde += 50
    return vistos


OBJETIVOS = {
    "23210314001": "Tomate Perita", "23210317001": "Tomate Cherry",
    "23210320001": "Zapallito Redondo", "23210315008": "Tomate Redondo",
    "23210349001": "Pimiento Verde", "23210306001": "Pepino",
    "23210304001": "Chaucha", "23210346001": "Pimiento Rojo",
    "23210416001": "Cherry Racimo", "23210317006": "Cherry Amarillo",
    "23210466001": "Pepino Mini",
}

print("=== ¿Aparecen en la descarga de C:3? ===")
c3 = traer(["C:3"])
refs = {}
for pid, p in c3.items():
    for it in p.get("items", []):
        for r in it.get("referenceId") or []:
            if r.get("Key") == "RefId":
                refs[r["Value"]] = pid
print(f"   bajados: {len(c3)} productos, {len(refs)} refIds")
for ref, nombre in OBJETIVOS.items():
    print(f"   {nombre:18} {ref} -> {'SI pid=' + refs[ref] if ref in refs else 'NO'}")

print()
print("=== Rangos de precio: con fq=P: cada tramo queda bajo el tope ===")
TRAMOS = [(0, 500), (500, 900), (900, 1200), (1200, 1500), (1500, 2000),
          (2000, 2500), (2500, 3000), (3000, 4000), (4000, 5000), (5000, 7000),
          (7000, 10000), (10000, 100000)]
traidos = {}
for lo, hi in TRAMOS:
    d = traer(["C:3", f"P:[{lo} TO {hi}]"])
    traidos.update(d)
    print(f"   P:[{lo} TO {hi}] -> {len(d)}")
print(f"   TOTAL union por precio: {len(traidos)} productos")

refs2 = set()
for p in traidos.values():
    for it in p.get("items", []):
        for r in it.get("referenceId") or []:
            if r.get("Key") == "RefId":
                refs2.add(r["Value"])
print()
print("=== Los 11 objetivos, con la union por precio ===")
falta = 0
for ref, nombre in OBJETIVOS.items():
    esta = ref in refs2
    if not esta:
        falta += 1
    print(f"   {nombre:18} {ref} -> {'SI' if esta else 'NO'}")
print(f"   Faltan: {falta}/11")
