# -*- coding: utf-8 -*-
r"""Los 251 de Frutas y Verduras de Jumbo, con las credenciales que usa su scraper."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

from http_rapido import totales, pedir_varios  # noqa: E402

print("=== totales por categoria de Frutas y Verduras (Jumbo) ===")
CATS = [
    ("Frutas y Verduras (C:3)", ["C:3"]),
    ("Frutas (C:48)", ["C:48"]),
    ("Verduras (C:49)", ["C:49"]),
    ("Especias (C:50)", ["C:50"]),
    ("Huevos (C:51)", ["C:51"]),
    ("Legumbres (C:52)", ["C:52"]),
    ("Organicos (C:10037)", ["C:10037"]),
]
rutas = [Jumbo._url(fqs, 0, 0) for _, fqs in CATS]
ts = totales(Jumbo.HOST, Jumbo.H, rutas, hilos=8, timeout=45)
for (nombre, _), t in zip(CATS, ts):
    print(f"   {nombre:26} -> {t}")

print()
print("=== descargar C:3 completo ===")
total = ts[0]
vistos = {}
for desde in range(0, min(total or 0, 3000), 50):
    cuerpos = pedir_varios(Jumbo.HOST, Jumbo.H, [Jumbo._url(["C:3"], desde, desde + 49)],
                           hilos=1, timeout=45)
    c = cuerpos[0] if cuerpos else None
    if not c:
        print(f"   corte en _from={desde}")
        break
    docs = json.loads(c)
    if not docs:
        break
    for d in docs:
        vistos[str(d.get("productId"))] = d
    if len(docs) < 50:
        break

print(f"   descargados: {len(vistos)} productos unicos")

print()
print("=== ¿por que nuestro JSONL tiene solo 103? ===")
jumbo_jsonl = {}
ids_jsonl = set()
for linea in open("D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    pid = str(d.get("id"))
    ids_jsonl.add(pid)
    cats = d.get("cats")
    if isinstance(cats, str):
        try:
            cats = json.loads(cats)
        except ValueError:
            cats = [cats]
    if any("/Frutas y Verduras" in str(c) for c in (cats or [])):
        jumbo_jsonl[pid] = d

en_descarga = set(vistos)
en_jsonl = set(jumbo_jsonl)
print(f"   en la descarga de C:3      : {len(en_descarga)}")
print(f"   con cat Frutas y Verduras : {len(en_jsonl)}")
print(f"   en descarga y NO en jsonl : {len(en_descarga - ids_jsonl)}")
print(f"   en jsonl: {len([i for i in en_jsonl if i in ids_jsonl])}")
