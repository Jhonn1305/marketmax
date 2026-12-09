# -*- coding: utf-8 -*-
r"""Union de la descarga por tramos de precio vs descarga plana de C:3."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

MALOS = {"23210315008": "Tomate Redondo", "23210349001": "Pimiento Verde",
         "23210346001": "Pimiento Rojo", "23210466001": "Pepino Mini"}
BUENOS = {"23210314001": "Tomate Perita", "23210317001": "Tomate Cherry",
          "23210320001": "Zapallito Redondo", "23210306001": "Pepino"}


def descargar(fqs, tope=2600):
    vistos = set()
    desde = 0
    while desde < tope:
        q = [f"_from={desde}", f"_to={desde + 49}", "sc=" + CANAL]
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
            for it in d.get("items", []):
                for r in it.get("referenceId") or []:
                    if r.get("Key") == "RefId":
                        vistos.add(r["Value"])
        if len(docs) < 50:
            break
        desde += 50
    return vistos


print("=== Descarga PLANA de C:3 (sin filtro de precio) ===")
plana = descargar(["C:3"])
print(f"   {len(plana)} refIds")
for refid, nombre in {**MALOS, **BUENOS}.items():
    print(f"   {nombre:20} {refid} -> {'SI' if refid in plana else 'NO'}")

print()
print("=== Descarga POR TRAMOS de precio (lo que hace el scraper) ===")
TRAMOS = [(0, 500), (500, 900), (900, 1200), (1200, 1500), (1500, 2000),
          (2000, 2500), (2500, 3000), (3000, 4000), (4000, 5000), (5000, 7000),
          (7000, 10000), (10000, 100000)]
por_tramos = set()
for lo, hi in TRAMOS:
    d = descargar(["C:3", f"P:[{lo} TO {hi}]"])
    por_tramos |= d
    print(f"   P:[{lo} TO {hi}] -> {len(d)}")
print(f"   union: {len(por_tramos)} refIds")
for refid, nombre in {**MALOS, **BUENOS}.items():
    print(f"   {nombre:20} {refid} -> {'SI' if refid in por_tramos else 'NO'}")

print()
print("=== ¿Que agrega la plana que los tramos no traen? ===")
solo_plana = plana - por_tramos
print(f"   en la plana y NO en los tramos: {len(solo_plana)}")
for refid in list(solo_plana)[:10]:
    print(f"      {refid}")
solo_tramos = por_tramos - plana
print(f"   en los tramos y NO en la plana: {len(solo_tramos)}")
