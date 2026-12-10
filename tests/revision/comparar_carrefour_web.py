# -*- coding: utf-8 -*-
r"""Comparar los 27 puntos de Carrefour con los 33 que vio el usuario."""
import json
import re

# Los 33 de la web (calle + numero + tipo + ciudad)
WEB = [
    ("Av. Acceso Este Lateral Sur", "Hipermercado", "Guaymallen"),
    ("San Juan 1128", "Express", "Mendoza"),
    ("Rivadavia 57", "Express", "Mendoza"),
    ("Roque Saenz Peña 121", "Express", "Mendoza"),
    ("Tiburcio Benegas 2306", "Express", "Mendoza"),
    ("Av. Colón 324", "Market", "Mendoza"),
    ("Av. Las Heras 306", "Express", "Mendoza"),
    ("Avenida Belgrano 1170", "Express", "Tupungato"),
    ("Azcuénaga 51", "Market", "Luján de Cuyo"),
    ("Las Heras 798", "Hipermercado", "Mendoza"),
    ("Balcarce 141", "MAXI", "Mendoza"),
    ("San Martin 169", "MAXI", "Mendoza"),
    ("Viamonte 3345", "Express", "Mendoza"),
    ("San Martin 8110", "Express", "Godoy Cruz"),
    ("Viamonte 4620", "Express", "Luján de Cuyo"),
    ("Viamonte 5366", "Express", "Luján de Cuyo"),
    ("Avenida Godoy Cruz 55", "Express", "Mendoza"),
    ("Hipolito Yrigoyen 2695", "Express", "Las Heras"),
    ("Av. San Martín 792", "Express", "Mendoza"),
    ("Aristides 287", "Express", "Mendoza"),
    ("Av. Colón 423", "Express", "Mendoza"),
    ("Ozamis sur S/N", "Express", "Mendoza"),
    ("Avenida San Martin Sur 1867", "Express", "Mendoza"),
    ("Av. España 1244", "Express", "Mendoza"),
    ("San Lorenzo 690", "Express", "Mendoza"),
    ("Pueyrredón 283/291", "Express", "Mendoza"),
    ("Paso de los Andes 2212", "Express", "Mendoza"),
    ("Juan Agustín Maza 2777", "Express", "Mendoza"),
    ("Montevideo 244", "Express", "Mendoza"),
    ("Ozamis 31", "Express", "Maipú"),
    ("Perito Moreno 341", "Express", "Mendoza"),
    ("Sarmiento 119", "Express", "Mendoza"),
    ("Bandera de los Andes 9685", "Express", "Mendoza"),
]

API = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_carrefour_puntos.json",
                     encoding="utf-8"))


def normaliza(t):
    t = str(t or "").lower()
    t = (t.replace("á", "a").replace("é", "e").replace("í", "i")
          .replace("ó", "o").replace("ú", "u").replace("ñ", "n"))
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return " ".join(t.split())


print(f"WEB: {len(WEB)} sucursales")
print(f"API: {len(API)} puntos")
print()


def coincide(calle_web, punto_api):
    a = normaliza(calle_web)
    b = normaliza(f"{punto_api.get('calle')} {punto_api.get('numero')}")
    b2 = normaliza(punto_api.get("nombre"))
    # comparar numeros de calle
    nums_a = set(re.findall(r"\d+", a))
    nums_b = set(re.findall(r"\d+", b)) | set(re.findall(r"\d+", b2))
    if nums_a & nums_b:
        # ademas, alguna palabra de la calle en comun
        pal_a = set(a.split()) - nums_a - {"av", "avenida", "de", "los", "las", "sur"}
        pal_b = set(b.split()) | set(b2.split())
        if pal_a & pal_b:
            return True
    return False


encontradas = 0
faltan = []
for calle, tipo, ciudad in WEB:
    match = next((p for p in API if coincide(calle, p)), None)
    if match:
        encontradas += 1
        print(f"   OK    {calle[:38]:40} {tipo:12} -> {match['nombre'][:34]}")
    else:
        faltan.append((calle, tipo, ciudad))
        print(f"   FALTA {calle[:38]:40} {tipo:12} ({ciudad})")

print()
print(f"encontradas: {encontradas}/{len(WEB)}")
print()
if faltan:
    print("=== las que faltan ===")
    for calle, tipo, ciudad in faltan:
        print(f"   {calle:34} {tipo:12} {ciudad}")

print()
print("=== puntos de la API que no estan en la web ===")
for p in API:
    hay = any(coincide(calle, p) for calle, _, _ in WEB)
    if not hay:
        print(f"   {p['nombre'][:44]:46} CP {p['cp']}")
