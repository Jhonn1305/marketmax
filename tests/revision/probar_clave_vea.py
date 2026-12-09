# -*- coding: utf-8 -*-
r"""Pruebas de clave_vea, es_granel y load_jsonl con el catalogo REAL."""
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/db")
from load import clave_vea, es_granel, is_valid_ean, load_jsonl  # noqa: E402
from pathlib import Path  # noqa: E402

print("=== es_granel ===")
casos = [
    ("2599278000006", True, "granel 13 digitos"),
    ("2513935000000", True, "granel 13 digitos"),
    ("7790645001199", False, "EAN de fabricante"),
    ("77940131", False, "EAN de 8 digitos"),
    ("21000067060", False, "11 digitos (no es banda interna de 13)"),
    ("", False, "vacio"),
    (None, False, "None"),
]
for ean, esperado, desc in casos:
    r = es_granel(ean)
    print(f"  {str(ean):16} {desc:36} -> {r} {'OK' if r == esperado else 'FALLA'}")
    assert r == esperado, (ean, r, esperado)

print()
print("=== clave_vea ===")
p1 = {"ean": "2599278000006", "refid": "23210314001", "name": "Tomate Perita"}
print(f"  granel con refid -> {clave_vea(p1)} (esperado 23210314001)")
assert clave_vea(p1) == "23210314001"

p2 = {"ean": "2571186000002", "refid": None, "name": "Cherry sin refid"}
print(f"  granel sin refid -> {clave_vea(p2)} (esperado None)")
assert clave_vea(p2) is None

p3 = {"ean": "7790645001199", "refid": "999", "name": "normal"}
print(f"  EAN normal       -> {clave_vea(p3)} (esperado el EAN)")
assert clave_vea(p3) == "7790645001199"

p4 = {"ean": "", "refid": None, "name": "sin nada"}
print(f"  sin ean          -> {clave_vea(p4)} (esperado None)")
assert clave_vea(p4) is None

print()
print("=== is_valid_ean ya NO rechaza la banda 200-299 ===")
for ean in ["2599278000006", "2513935000000", "2995731000000"]:
    print(f"  {ean} -> {'VALIDO' if is_valid_ean(ean) else 'RECHAZADO'}")
    assert is_valid_ean(ean)
print("  978/979 (libros) sigue rechazado:", not is_valid_ean("9781234567897"))
assert not is_valid_ean("9781234567897")

print()
print("=== load_jsonl con el catalogo REAL (ya trae refid) ===")
ruta = Path("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl")
d = load_jsonl(ruta, "VEA", 1000)
print(f"  filas cargadas: {len(d)}")
granel = [k for k, v in d.items() if es_granel(v.get("ean"))]
print(f"  granel cargado (esperado: >0, el catalogo ya trae refid): {len(granel)}")
# La clave de un granel es su RefId, no el EAN volatil. Si la clave ES el EAN,
# es que entro un granel huerfano y el historial se va a partir en dos.
clave_es_ean = [k for k in granel if d[k].get("ean") == k]
print(f"  granel con clave = EAN (MAL, partiria el historial): {len(clave_es_ean)}")
assert not clave_es_ean, "un granel no puede tener el EAN como clave"
for k in granel[:3]:
    print(f"     clave={k} ean={d[k].get('ean')} {d[k].get('name', '')[:34]}")
print("  OK: el granel entra con RefId como clave")
