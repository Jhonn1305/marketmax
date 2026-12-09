# -*- coding: utf-8 -*-
r"""¿Por que nuestro chequeo cuenta 103 y no 251? Comparar criterios."""
import json

RUTA = "D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl"


def cats_de(d):
    c = d.get("cats")
    if isinstance(c, str):
        try:
            return json.loads(c)
        except ValueError:
            return [c]
    return c or []


criterios = {
    "contiene 'Frutas y Verduras'": lambda cs: any("Frutas y Verduras" in str(c) for c in cs),
    "empieza el 1er nivel con Frutas": lambda cs: any(
        [p for p in str(c).split("/") if p][:1] == ["Frutas y Verduras"] for c in cs),
    "contiene 'Verduras/' o 'Frutas/'": lambda cs: any(
        "/Frutas y Verduras/Verduras/" in str(c) or "/Frutas y Verduras/Frutas/" in str(c)
        for c in cs),
}

n = 0
conteo = {k: 0 for k in criterios}
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cs = cats_de(d)
    for nombre, fn in criterios.items():
        if fn(cs):
            conteo[nombre] += 1

print(f"Productos en el JSONL de Jumbo: {n}")
print()
for nombre, k in conteo.items():
    print(f"   {nombre:42} -> {k}")

print()
print("=== ¿El JSONL entero es de Frutas y Verduras, o de todo? ===")
nivel1 = {}
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    for c in cats_de(d):
        partes = [p for p in str(c).split("/") if p]
        if partes:
            nivel1[partes[0]] = nivel1.get(partes[0], 0) + 1
for c, k in sorted(nivel1.items(), key=lambda x: -x[1])[:12]:
    print(f"   {k:6}  {c}")
