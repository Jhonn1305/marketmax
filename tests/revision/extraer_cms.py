# -*- coding: utf-8 -*-
r"""Extraer las sucursales desde el GraphQL del CMS de Carrefour."""
import json

from playwright.sync_api import sync_playwright

capturado = None
peticion = None

with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1400, "height": 900})

    def on_response(res):
        global capturado, peticion
        if "graphql" not in res.url:
            return
        try:
            cuerpo = res.text()
        except Exception:
            return
        if "addressLineOne" in cuerpo and len(cuerpo) > 5000:
            if capturado is None or len(cuerpo) > len(capturado):
                capturado = cuerpo
                peticion = {"url": res.url,
                            "post": res.request.post_data}

    pg.on("response", on_response)
    pg.goto("https://www.carrefour.com.ar/sucursales",
            wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(12000)
    nav.close()

if not capturado:
    print("no se capturo nada")
    raise SystemExit(1)

print(f"respuesta capturada: {len(capturado):,} bytes")
print(f"url: {peticion['url'][:120]}")
print(f"post: {str(peticion['post'])[:400]}")
print()

d = json.loads(capturado)
docs = (d.get("data") or {}).get("documents") or []
print(f"documentos: {len(docs)}")

sucursales = []
for doc in docs:
    campos = {f.get("key"): f.get("value") for f in (doc.get("fields") or [])}
    sucursales.append(campos)

# Ver que campos tienen
if sucursales:
    claves = sorted(sucursales[0].keys())
    print(f"campos disponibles: {claves}")
    print()

print("=== sucursales de MENDOZA ===")
mendoza = []
for s in sucursales:
    texto = " ".join(str(v) for v in s.values() if v).lower()
    if "mendoza" in texto:
        mendoza.append(s)

print(f"{len(mendoza)} de {len(sucursales)}")


def campo(s, *nombres):
    for n in nombres:
        v = s.get(n)
        if v:
            return v
    return ""


for s in mendoza:
    nombre = campo(s, "storeName", "name", "title", "friendlyName", "nombre")
    calle = campo(s, "addressLineOne", "street", "address")
    ciudad = campo(s, "city", "addressCity", "localidad")
    cp = campo(s, "postalCode", "zip", "cp")
    tipo = campo(s, "type", "storeType", "tipo", "category")
    print(f"   {str(nombre)[:34]:36} {str(calle)[:30]:32} "
          f"{str(ciudad)[:14]:16} CP {cp} | {tipo}")

json.dump(sucursales, open(
    "D:/Escritorio/MARKETMAX/tests/revision/_carrefour_cms.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("guardado en _carrefour_cms.json")
