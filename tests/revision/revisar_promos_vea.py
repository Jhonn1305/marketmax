# -*- coding: utf-8 -*-
r"""¿VEA realmente perdio las promociones, o es el nuevo fase_a?"""
import json

RUTA = "D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl"

n = 0
con_dto = 0
con_promo = 0
con_final = 0
distinto = 0
ejemplos = []
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    if d.get("discount"):
        con_dto += 1
    if d.get("promo_name"):
        con_promo += 1
    if d.get("price_final"):
        con_final += 1
    p, f = d.get("price"), d.get("price_final")
    if p and f and abs(p - f) > 0.01:
        distinto += 1
        if len(ejemplos) < 8:
            ejemplos.append((d.get("name"), p, f, d.get("discount"), d.get("promo_name")))

print(f"filas                     : {n}")
print(f"con campo discount        : {con_dto}")
print(f"con campo promo_name      : {con_promo}")
print(f"con price_final           : {con_final}")
print(f"price != price_final      : {distinto}")
print()
print("=== ejemplos con diferencia ===")
for nombre, p, f, dto, promo in ejemplos:
    print(f"   {str(nombre)[:38]:40} price={p:>9} final={f:>9} dto={dto} promo={promo}")
