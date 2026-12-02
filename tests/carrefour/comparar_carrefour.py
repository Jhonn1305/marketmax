"""Comparar el JSONL NUEVO de Carrefour contra el ANTERIOR.

Sirve para detectar dos cosas antes de cargar a la base:
  1. productos cuyo precio cambio MUCHO (posible error de scrape)
  2. descuentos que desaparecieron (promos vencidas)

Ojo: Carrefour tiene promos rotativas, asi que un cambio de precio es normal.
Lo que NO es normal es un precio que se multiplica o divide por potencias de 10
(error de unidades) o un producto que sale del catalogo.
"""
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent / "CARREFOUR"


def cargar(p):
    d = {}
    if not Path(p).exists():
        return d
    with open(p, encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                o = json.loads(linea)
                d[o["ean"]] = o
    return d


viejo = cargar(BASE / "carrefour_catalogo_v1.jsonl.antes")
nuevo = cargar(BASE / "carrefour_catalogo_v1.jsonl")

print(f"=== antes: {len(viejo)}  ahora: {len(nuevo)} ===")

perdidos = set(viejo) - set(nuevo)
nuevos = set(nuevo) - set(viejo)
print(f"  que ya no estan: {len(perdidos)}")
print(f"  productos nuevos: {len(nuevos)}")

comunes = set(viejo) & set(nuevo)
print(f"  en comun: {len(comunes)}")

igual = distinto = 0
grandes = []
for e in comunes:
    a, b = viejo[e], nuevo[e]
    pa, pb = a.get("price"), b.get("price")
    if pa is None or pb is None:
        continue
    if abs(pa - pb) < 0.02:
        igual += 1
    else:
        distinto += 1
        ratio = max(pa, pb) / min(pa, pb) if min(pa, pb) > 0 else 999
        if ratio > 5:
            grandes.append((e, a.get("name")[:42], pa, b.get("discount"), pb,
                            b.get("discount"), ratio))

print(f"\n  mismo precio : {igual}")
print(f"  precio distinto: {distinto} ({100 * distinto / max(len(comunes), 1):.1f}%)")

if grandes:
    print(f"\n  cambios GRANDES (>5x), posibles errores:")
    for e, nom, pa, da, pb, db_, r in grandes[:12]:
        print(f"    {nom:42} ${pa:>10,.0f} {str(da):>5} -> ${pb:>10,.0f} {str(db_):>5}  ({r:.0f}x)")
else:
    print("\n  sin cambios mayores a 5x: no hay errores de unidades.")

print("\n=== el hermetico San Remo ===")
for e in ("7896359015160",):
    a = viejo.get(e) or {}
    b = nuevo.get(e) or {}
    print(f"  antes: price={a.get('price')} list={a.get('list_price')} dto={a.get('discount')}")
    print(f"  ahora: price={b.get('price')} list={b.get('list_price')} dto={b.get('discount')}")

print("\n=== descuentos que se cayeron ===")
cayeron = [e for e in comunes
           if viejo[e].get("discount") and not nuevo[e].get("discount")]
print(f"  {len(cayeron)} productos perdieron el descuento (promos vencidas)")
for e in cayeron[:6]:
    a, b = viejo[e], nuevo[e]
    print(f"    {str(a.get('name'))[:46]:46} ${a['price']:>10,.0f} {a['discount']:>5} -> "
          f"${b['price']:>10,.0f}")
