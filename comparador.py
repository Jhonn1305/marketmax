"""comparador.py — cruza VEA y COTO por EAN real (GTIN global).

Ubicación: D:\Escritorio\MARKETMAX\comparador.py (raíz, no en VEA/)
Funciona desde cualquier CWD (usa __file__ como base).
"""
import csv
import json
from pathlib import Path
from collections import Counter, defaultdict

BASE = Path(__file__).resolve().parent          # MARKETMAX/
VEA  = BASE / "VEA"  / "vea_catalogo_v4.jsonl"
COTO = BASE / "COTO" / "coto_catalogo_v1.jsonl"
por_cat = defaultdict(lambda: {"vea": 0, "coto": 0, "emp": 0})

def is_comparable_ean(ean):
    """GTIN real, no código interno de tienda ni ISBN."""
    if not ean or not isinstance(ean, str) or not ean.isdigit():
        return False
    if len(ean) not in (8, 12, 13, 14):
        return False
    p = int(ean[:3])
    if 200 <= p <= 299:     # restricted / in-store (incluye 280 de COTO)
        return False
    if 978 <= p <= 979:     # ISBN (libros)
        return False
    return True

def load(path):
    if not path.exists():
        raise SystemExit(f"Falta {path}")
    d = {}
    for line in path.open(encoding="utf-8"):
        p = json.loads(line)
        ean = p.get("ean") or ""
        if not is_comparable_ean(ean):
            continue
        if p.get("price") is None or not p.get("available"):
            continue
        d[ean] = p
    return d

vea  = load(VEA)
coto = load(COTO)

comunes = set(vea) & set(coto)
print(f"VEA  (EAN real + precio + stock): {len(vea)}")
print(f"COTO (EAN real + precio + stock): {len(coto)}")
print(f"Productos comparables:            {len(comunes)}\n")

if not comunes:
    raise SystemExit("Sin matches — revisar EANs o filtros")

rows = []
for ean in comunes:
    v, c = vea[ean], coto[ean]
    dif = c["price"] - v["price"]
    rows.append((abs(dif), ean, v, c, dif))

rows.sort(reverse=True)

print("=== Top 10 diferencias absolutas ===")
for _, ean, v, c, dif in rows[:10]:
    ganador = "VEA" if dif > 0 else "COTO"
    print(f"{ean} | {v['name'][:42]:42} | "
          f"VEA ${v['price']:>9.0f} | COTO ${c['price']:>9.0f} | "
          f"{ganador} -${abs(dif):.0f}")

# Después del bloque "Top 10 absolutas"
print("\n=== Top 10 diferencias porcentuales (sobre el más caro) ===")
rows_pct = sorted(
    [(abs(dif) / max(v["price"], c["price"]), ean, v, c, dif)
     for _, ean, v, c, dif in rows],
    reverse=True,
)
for pct, ean, v, c, dif in rows_pct[:10]:
    ganador = "VEA" if dif > 0 else "COTO"
    print(f"{ean} | {v['name'][:42]:42} | "
          f"VEA ${v['price']:>9.0f} | COTO ${c['price']:>9.0f} | "
          f"{ganador} -{pct*100:5.1f}%")

for _, ean, v, c, dif in rows:
    cat = (v["cats"][-1] if v.get("cats") else "Sin categoría").strip("/").split("/")[0] or "Sin categoría"
    if dif > 0: por_cat[cat]["vea"] += 1
    elif dif < 0: por_cat[cat]["coto"] += 1
    else: por_cat[cat]["emp"] += 1

print("\n=== Victorias por categoría VEA ===")
for cat, w in sorted(por_cat.items(), key=lambda x: -(x[1]["vea"] + x[1]["coto"]))[:10]:
    total = w["vea"] + w["coto"]
    print(f"  {cat:30} VEA {w['vea']:>4} | COTO {w['coto']:>4} | ({w['vea']/total*100:.0f}% VEA)")

out = BASE / "comparaciones.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["ean", "name", "brand", "vea_price", "coto_price",
                "dif", "mas_barato", "vea_link", "coto_link"])
    for _, ean, v, c, dif in rows:
        w.writerow([ean, v["name"], v.get("brand") or "",
                    f"{v['price']:.2f}", f"{c['price']:.2f}",
                    f"{dif:.2f}",
                    "VEA" if dif > 0 else "COTO",
                    v.get("link") or "", c.get("link") or ""])
print(f"\nCSV: {out} ({len(rows)} filas)")

vea_wins  = sum(1 for *_, d in rows if d > 0)
coto_wins = sum(1 for *_, d in rows if d < 0)
empates   = sum(1 for *_, d in rows if d == 0)
print(f"\nVEA más barato:  {vea_wins} ({vea_wins/len(rows)*100:.1f}%)")
print(f"COTO más barato: {coto_wins} ({coto_wins/len(rows)*100:.1f}%)")
print(f"Empate:          {empates}")