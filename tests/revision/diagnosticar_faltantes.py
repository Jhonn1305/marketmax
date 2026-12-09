# -*- coding: utf-8 -*-
r"""¿Por que la descarga masiva no trae 4 verduras que la API si tiene?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

FALTAN = [("Tomate Redondo", "23210315008"),
          ("Pimiento Verde", "23210349001"),
          ("Pimiento Rojo", "23210346001"),
          ("Pepino Mini X Kg", "23210466001")]

# Precios de la web (los que copio el usuario)
PRECIO_WEB = {"23210315008": 3290, "23210349001": 7590,
              "23210346001": 8990, "23210466001": 5990}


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
    out = set()
    for d in docs:
        if "_e" in d:
            continue
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId":
                    out.add(r["Value"])
    return out


print("=== 1) ¿Vienen en la categoría C:3 SIN ningun filtro? ===")
todos = set()
desde = 0
while desde < 3000:
    docs = pedir(["C:3"], desde)
    if not docs or "_e" in docs[0]:
        print(f"   corte en {desde}: {docs[0].get('_e') if docs else 'vacio'}")
        break
    if not docs:
        break
    todos |= refids(docs)
    if len(docs) < 50:
        break
    desde += 50
print(f"   C:3 devolvio {len(todos)} refIds")
for nombre, refid in FALTAN:
    print(f"   {nombre:20} {refid} -> {'SI' if refid in todos else 'NO'}")

print()
print("=== 2) ¿Los devuelve el buscador por su nombre? ===")
for nombre, refid in FALTAN:
    docs = pedir([], 0, 0)
    url = (CS + "?ft=" + urllib.parse.quote(nombre) + "&sc=" + CANAL +
           "&_from=0&_to=9&hideUnavailableItems=true")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        print(f"   {nombre:20} ERROR {e}")
        continue
    r = refids(d)
    print(f"   {nombre:20} busqueda devuelve {len(d)} -> {'SI' if refid in r else 'NO'}")

print()
print("=== 3) ¿Estan DENTRO del rango de precio que usa el scraper? ===")
for nombre, refid in FALTAN:
    precio = PRECIO_WEB[refid]
    # el scraper usa tramos; probar el tramo que le corresponde
    docs = pedir(["C:3", f"P:[{precio - 200} TO {precio + 200}]"], 0, 50)
    r = refids(docs)
    print(f"   {nombre:20} ${precio} tramo P:[{precio - 200} TO {precio + 200}] "
          f"-> {'SI' if refid in r else 'NO'} ({len(docs)} productos)")

print()
print("=== 4) ¿El campo IsAvailable? Los filtra hideUnavailableItems ===")
for nombre, refid in FALTAN:
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    if not d:
        print(f"   {nombre:20} la API no lo devuelve")
        continue
    p = d[0]
    for it in p.get("items", [])[:1]:
        for s in it.get("sellers", [])[:1]:
            o = s.get("commertialOffer", {})
            print(f"   {nombre:20} IsAvailable={o.get('IsAvailable')} "
                  f"qty={o.get('AvailableQuantity')} Price={o.get('Price')} "
                  f"categorias={p.get('categories')}")
