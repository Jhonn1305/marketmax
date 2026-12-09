# -*- coding: utf-8 -*-
r"""¿Jumbo trae los 251 de Frutas y Verduras? ¿Como los cuenta el chequeo?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = (cfg.get("jumbo_segment_cookie") or cfg.get("vtex_segment")
       or cfg.get("vea_segment_cookie"))
CANAL = str(cfg.get("jumbo_salesChannel", cfg.get("vea_salesChannel", "1")))
CS = "https://www.jumbo.com.ar/api/catalog_system/pub/products/search"

print(f"segmento={len(SEG) if SEG else 0} chars, canal={CANAL}")


def total(fqs):
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        r.read()
        res = r.headers.get("resources")
        return int(res.split("/")[-1]) if res and "/" in res else None
    except Exception as e:
        return f"ERR {e}"


print()
print("=== totales reales de Jumbo (header resources) ===")
for nombre, fqs in [
    ("C:3 Frutas y Verduras", ["C:3"]),
    ("C:49 Verduras", ["C:49"]),
    ("C:48 Frutas", ["C:48"]),
    ("C:51 Huevos", ["C:51"]),
    ("C:52 Legumbres", ["C:52"]),
]:
    print(f"   {nombre:26} -> {total(fqs)}")

print()
print("=== ¿que hay en nuestro JSONL de Jumbo? ===")


def parsear_cats(d):
    c = d.get("cats")
    if isinstance(c, str):
        try:
            return json.loads(c)
        except ValueError:
            return [c]
    return c or []


n = 0
nivel1 = {}
detalle = []
for linea in open(RAIZ + "/JUMBO/jumbo_catalogo_v1.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cats = [str(c) for c in parsear_cats(d)]
    if any("/Frutas y Verduras" in c for c in cats):
        detalle.append(d)
        for c in cats:
            if "/Frutas y Verduras" in c:
                nivel1[c] = nivel1.get(c, 0) + 1

print(f"   productos totales Jumbo : {n}")
print(f"   con 'Frutas y Verduras': {len(detalle)}")
print()
print("   desglose por categoria:")
for c, k in sorted(nivel1.items(), key=lambda x: -x[1]):
    print(f"      {k:5}  {c}")
