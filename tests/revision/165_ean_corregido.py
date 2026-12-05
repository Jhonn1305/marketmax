"""Sonda 76: corregida. Los EAN compartidos por productos DISTINTOS.

La sonda anterior comparaba el `slug` del link, pero Atomo no tiene link, asi
que todo daba 0 palabras en comun y salieron 1.674 falsos positivos
(todos COTO-Atomo con el mismo nombre).

Ahora se usan los NOMBRES REALES de cada cadena. El nombre de Carrefour y
Jumbo ya viene en `store_prices.link` pero el nombre en si esta en el
`products.name`, que es UNO SOLO por EAN (el ultimo que se cargo).

Para saber el nombre que usa cada cadena hay que mirar los JSONL, que es
donde esta el nombre tal cual lo publica cada sitio.

Se mide:
  A) cuantos EAN tienen nombre muy distinto entre dos cadenas (con los JSONL)
  B) el caso Silisur
  C) cuantos de esos afectan al comparador (precios distintos)
"""
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
ARCHIVOS = {
    "vea": BASE / "VEA" / "vea_catalogo_v4.jsonl",
    "coto": BASE / "COTO" / "coto_catalogo_v1.jsonl",
    "jumbo": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
    "carrefour": BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl",
    "atomo": BASE / "ATOMO" / "atomo_catalogo_v1.jsonl",
}

VACIAS = {
    "de", "del", "la", "el", "los", "las", "con", "x", "por", "para", "y",
    "gr", "grs", "g", "kg", "ml", "cc", "lt", "lts", "cm", "mm", "un",
    "uni", "u", "pack", "caja", "bolsa", "botella", "envase", "pote", "sob",
}


def normalizar(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore")
    s = s.decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return s


def palabras(s):
    return {p for p in normalizar(s).split() if len(p) >= 3 and p not in VACIAS}


# cargar: {ean: {super: (nombre, precio)}}
por_ean = defaultdict(dict)
for sid, ruta in ARCHIVOS.items():
    if not ruta.exists():
        print(f"  [AVISO] no existe {ruta.name}")
        continue
    n = 0
    for linea in open(ruta, encoding="utf-8"):
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        ean = d.get("ean")
        nom = d.get("name")
        if not ean or not nom:
            continue
        precio = d.get("price_final") or d.get("price")
        por_ean[ean][sid] = (nom, precio)
        n += 1
    print(f"  {sid:<10} {n} productos con nombre")

en_dos = {e: v for e, v in por_ean.items() if len(v) >= 2}
print(f"\nEAN presentes en 2+ cadenas: {len(en_dos)}")

pares = []
for ean, por_super in en_dos.items():
    supers = list(por_super)
    for i in range(len(supers)):
        for j in range(i + 1, len(supers)):
            a, b = supers[i], supers[j]
            na, pa = por_super[a]
            nb, pb = por_super[b]
            wa, wb = palabras(na), palabras(nb)
            if not wa or not wb:
                continue
            ratio = len(wa & wb) / min(len(wa), len(wb))
            if ratio < 0.4:
                pares.append({"ean": ean, "a": a, "b": b, "name_a": na,
                              "name_b": nb, "price_a": pa, "price_b": pb,
                              "ratio": round(ratio, 2)})

print(f"\nPARES con nombres distintos (<40% de palabras en comun): {len(pares)}")
print(f"EAN afectados: {len({p['ean'] for p in pares})}")

print("\n" + "=" * 78)
print("LOS 15 CON MENOS COINCIDENCIA")
print("=" * 78)
pares.sort(key=lambda x: x["ratio"])
for c in pares[:15]:
    print(f"\n  EAN {c['ean']}  ratio {c['ratio']}")
    print(f"    {c['a']:<10} {c['name_a'][:62]}")
    print(f"    {c['b']:<10} {c['name_b'][:62]}")

print("\n" + "=" * 78)
print("EL CASO SILISUR (EAN 7796399000563)")
print("=" * 78)
for c in pares:
    if c["ean"] == "7796399000563":
        print(f"  {c['a']:<10} ${c['price_a'] or 0:>9,.0f}  {c['name_a']}")
        print(f"  {c['b']:<10} ${c['price_b'] or 0:>9,.0f}  {c['name_b']}")
if not any(c["ean"] == "7796399000563" for c in pares):
    print("  no se detecto como conflicto")

print("\n" + "=" * 78)
print("IMPACTO EN EL COMPARADOR")
print("=" * 78)
con_precio = [c for c in pares if c["price_a"] and c["price_b"]]
print(f"  pares con precio en las dos: {len(con_precio)}")
grande = [c for c in con_precio
          if abs(c["price_a"] - c["price_b"]) > 0.4 * max(c["price_a"],
                                                          c["price_b"])]
print(f"  pares con >40% de diferencia de precio: {len(grande)}")
por_super = defaultdict(int)
for c in pares:
    por_super[(c["a"], c["b"])] += 1
print(f"  por par de cadenas: {dict(por_super)}")
