# -*- coding: utf-8 -*-
r"""¿En que paso se descartan? catalogo v4 -> duplicar -> db."""
import glob
import json
import os

RAIZ = "D:/Escritorio/MARKETMAX"
REFS = {
    "23210314001": "Tomate Perita", "23210317001": "Tomate Cherry",
    "23210320001": "Zapallito Redondo", "23210315008": "Tomate Redondo",
    "23210349001": "Pimiento Verde", "23210306001": "Pepino",
    "23210304001": "Chaucha", "23210346001": "Pimiento Rojo",
    "23210416001": "Cherry Racimo", "23210317006": "Cherry Amarillo",
    "23210466001": "Pepino Mini",
}
EANS = {"2599278000006", "2571186000002", "2599285000006", "2549517000007",
        "2598132000008", "2599276000008", "2599274000000", "2591219000007",
        "2545905000000", "2593440000009", "2566736000007"}

print("=== archivos de VEA ===")
for f in sorted(glob.glob(RAIZ + "/VEA/*.jsonl")):
    n = 0
    hits_ean = []
    hits_ref = []
    for linea in open(f, encoding="utf-8"):
        linea = linea.strip()
        if not linea:
            continue
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        n += 1
        ean = str(d.get("ean") or "")
        if ean in EANS:
            hits_ean.append(d.get("name"))
        texto = json.dumps(d, ensure_ascii=False)
        for r in REFS:
            if r in texto:
                hits_ref.append(f"{REFS[r]}({r})")
                break
    print(f"\n{os.path.basename(f)}  filas={n}")
    print(f"   por EAN:  {len(hits_ean)}  {hits_ean[:4]}")
    print(f"   por texto: {len(hits_ref)} {hits_ref[:4]}")

print()
print("=== ¿que campos trae una fila? ===")
for f in sorted(glob.glob(RAIZ + "/VEA/*.jsonl")):
    with open(f, encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if linea:
                d = json.loads(linea)
                print(os.path.basename(f), "->", sorted(d.keys()))
                print("   ejemplo:", json.dumps(d, ensure_ascii=False)[:400])
                break
