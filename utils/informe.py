"""informe.py - resumen legible del dia y control de integridad.

QUE HACE
Despues de `load.py`, compara la base de HOY contra un sello guardado de la
corrida ANTERIOR y escribe un changelog con lo que cambio:

    Descuentos vencidos / nuevos
    Productos que ganaron / perdieron stock
    Precios subidos / bajados
    Precios cambiados de forma sospechosa (> 2x)

Ademas HACE EL CONTROL DE INTEGRIDAD: verifica que cada super haya traido una
cantidad razonable de productos. Si uno trajo poco o nada, la corrida NO debe
darse por buena aunque todos los procesos hayan devuelto 0.

El sello queda en `db/sello_<super>.json`; el changelog del dia en
`logs/changelog_<fecha>.json` y se imprime en la consola.

USO
    python utils\\informe.py             # informe + control de integridad
    python utils\\informe.py --sello      # solo guardar el sello (sin informe)
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, date
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
LOGS = BASE / "logs"
SELLO = BASE / "db" / "sello_antes.json"

SUPERS = {
    "vea": "VEA", "coto": "COTO", "jumbo": "Jumbo",
    "carrefour": "Carrefour", "atomo": "Átomo",
}

# Minimos de integridad: si un super trae menos que esto, algo fallo.
# Medidos el 4/12 sobre la base real, con margen hacia abajo.
# Carrefour bajo de 10.000 a 7.000 el 4/12 al pasar a leer IsAvailable con la
# cookie de la sucursal (Godoy Cruz): el catalogo general era optimista y
# contaba 16.000 productos con stock que la sucursal no tiene. 7.144 es el
# numero REAL; el minimo viejo habria hecho fallar el informe todos los dias.
MINIMOS = {
    "vea": 4000,
    "coto": 10000,
    "jumbo": 6500,
    "carrefour": 6000,
    "atomo": 2000,
}

# Un precio que se multiplica o divide por mas de esto entre dos corridas es
# error de unidades, no una oferta.
SOSPECHOSO = 2.5


def foto():
    """Estado completo de la base, para comparar despues."""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    out = {"fecha": datetime.now().isoformat(timespec="seconds"), "supers": {}}
    for sid in SUPERS:
        filas = con.execute(
            "select ean, price, discount, available from store_prices "
            "where store_id = ?", (sid,)).fetchall()
        out["supers"][sid] = {
            "total": len(filas),
            "con_precio": sum(1 for f in filas if f["price"] is not None),
            "con_stock": sum(1 for f in filas if f["available"] == 1),
            "con_descuento": sum(1 for f in filas if f["discount"]),
            # el detalle hace falta para comparar precio a precio
            "precios": {f["ean"]: f["price"] for f in filas},
            "descuentos": {f["ean"]: f["discount"] for f in filas if f["discount"]},
            "stock": {f["ean"]: f["available"] for f in filas if f["available"] == 1},
        }
    con.close()
    return out


def leer_sello():
    if not SELLO.exists():
        return None
    try:
        return json.loads(SELLO.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def comparar(antes, ahora):
    """Cambios por super. Devuelve {super: dict}.

    Sin corrida anterior no hay comparacion posible: devuelve todo en cero y
    `sin_base=True`, para no mostrar 18.000 "descuentos nuevos" que en realidad
    son simplemente los que ya estaban.
    """
    sin_base = not antes
    res = {}
    for sid in SUPERS:
        a = (antes or {}).get("supers", {}).get(sid) or {}
        h = ahora["supers"][sid]

        if sin_base:
            res[sid] = {
                "total": h["total"], "con_stock": h["con_stock"],
                "con_descuento": h["con_descuento"],
                "descuentos_vencidos": [], "descuentos_nuevos": [],
                "nuevos_sin_stock": [], "nuevos_con_stock": [],
                "precios_subieron": 0, "precios_bajaron": 0,
                "precios_iguales": 0, "sospechosos": 0, "peores": [],
            }
            continue

        dto_a = set(a.get("descuentos", {}))
        dto_h = set(h["descuentos"])
        stock_a = set(a.get("stock", {}))
        stock_h = set(h["stock"])
        precios_a = a.get("precios", {}) or {}
        precios_h = h["precios"]

        subidas = bajadas = sospechosos = mismos = 0
        peores = []
        for ean, p in precios_h.items():
            viejo = precios_a.get(ean)
            if not viejo or not p:
                continue
            if abs(p - viejo) < 0.02:
                mismos += 1
                continue
            ratio = max(p, viejo) / min(p, viejo)
            if ratio > SOSPECHOSO:
                sospechosos += 1
                if len(peores) < 3:
                    peores.append((ean, viejo, p, ratio))
            if p > viejo:
                subidas += 1
            else:
                bajadas += 1

        res[sid] = {
            "total": h["total"],
            "con_stock": h["con_stock"],
            "con_descuento": h["con_descuento"],
            "descuentos_vencidos": sorted(dto_a - dto_h),
            "descuentos_nuevos": sorted(dto_h - dto_a),
            "nuevos_sin_stock": sorted(stock_a - stock_h),
            "nuevos_con_stock": sorted(stock_h - stock_a),
            "precios_subieron": subidas,
            "precios_bajaron": bajadas,
            "precios_iguales": mismos,
            "sospechosos": sospechosos,
            "peores": peores,
        }
    return res


def integridad(ahora, antes):
    """Lista de problemas. Vacia = todo bien.

    El control tiene dos partes:
      1. ABSOLUTO: cada super tiene que tener al menos MINIMOS[sid] productos
         con stock. Pilla el caso "el scraper devolvio 0 y se cargo igual".
      2. RELATIVO: contra la corrida anterior no puede caer mas de la mitad.
         Pilla el caso "el super respondio a medias".

    OJO: esto mira la BASE, no el sello. Si la base todavia tiene los datos de
    ayer porque el scraper fallo, la parte 1 no lo ve — para eso esta la etapa
    que fallo en la cadena, que ya deja el codigo de error.
    """
    problemas = []
    for sid, nombre in SUPERS.items():
        h = ahora["supers"][sid]
        minimo = MINIMOS[sid]
        if h["con_stock"] < minimo:
            problemas.append(
                f"{nombre}: solo {h['con_stock']:,} productos con stock "
                f"(minimo {minimo:,})".replace(",", "."))
        if not antes:
            continue
        a = antes.get("supers", {}).get(sid) or {}
        prev = a.get("con_stock", 0)
        if prev and h["con_stock"] < prev * 0.5:
            problemas.append(
                f"{nombre}: cayo de {prev:,} a {h['con_stock']:,} productos "
                f"con stock (mas de la mitad)".replace(",", "."))
    return problemas


def revisar_fuentes(antes, ahora):
    """Compara los TOTALES: si un super no trajo nada nuevo, algo fallo.

    A diferencia de `integridad`, esto SI usa el sello: si VEA traia 23.562
    productos ayer y hoy trae los mismos 23.562 sin cambios, es sospechoso
    (puede que el scraper haya fallado y no se haya tocado el JSONL).
    """
    avisos = []
    if not antes:
        return avisos
    for sid, nombre in SUPERS.items():
        a = antes.get("supers", {}).get(sid) or {}
        h = ahora["supers"][sid]
        if not a.get("total"):
            continue
        if h["total"] < a["total"] * 0.8:
            avisos.append(
                f"{nombre}: trajo {h['total']:,} productos hoy contra "
                f"{a['total']:,} ayer".replace(",", "."))
    return avisos


def imprimir(cambios, problemas, avisos, ahora, antes):
    total_dto_v = sum(len(v["descuentos_vencidos"]) for v in cambios.values())
    total_dto_n = sum(len(v["descuentos_nuevos"]) for v in cambios.values())
    total_ss = sum(len(v["nuevos_sin_stock"]) for v in cambios.values())
    total_cs = sum(len(v["nuevos_con_stock"]) for v in cambios.values())
    total_sub = sum(v["precios_subieron"] for v in cambios.values())
    total_baj = sum(v["precios_bajaron"] for v in cambios.values())
    total_sos = sum(v["sospechosos"] for v in cambios.values())

    ancho = 46
    print()
    print("=" * 70)
    print(f"  CHANGELOG {date.today():%d/%m/%Y} — MARKETMAX")
    print("=" * 70)
    if antes:
        print(f"  comparado contra la corrida del {antes['fecha'][:10]}")
    else:
        print("  Primera corrida con informe: se guarda el estado base.")
        print("  El changelog con los cambios aparece desde la proxima vez.")
    print()
    if antes:
        print(f"  {'':<{ancho}}{'CANTIDAD':>12}")
        print("  " + "-" * (ancho + 12))
        filas = [
            ("Descuentos vencidos (se quitaron)", total_dto_v),
            ("Descuentos nuevos (se agregaron)", total_dto_n),
            ("Productos que se quedaron sin stock", total_ss),
            ("Productos que volvieron a tener stock", total_cs),
            ("Precios que subieron", total_sub),
            ("Precios que bajaron", total_baj),
            ("Precios sospechosos (>2,5x)", total_sos),
        ]
        for texto, valor in filas:
            print(f"  {texto:<{ancho}}{valor:>12,}".replace(",", "."))
        print()
    print(f"  {'':<{ancho}}{'CON STOCK':>12}")
    print("  " + "-" * (ancho + 12))
    for sid, nombre in SUPERS.items():
        h = ahora["supers"][sid]
        print(f"  {nombre:<{ancho}}{h['con_stock']:>12,}".replace(",", "."))

    # detalle de los peores, si hay
    for sid, v in cambios.items():
        if v["peores"]:
            print(f"\n  [!] {SUPERS[sid]}: precios que cambiaron mas de "
                  f"{SOSPECHOSO}x")
            for ean, viejo, nuevo, ratio in v["peores"]:
                print(f"      {ean}: ${viejo:,.0f} -> ${nuevo:,.0f} "
                      f"({ratio:.1f}x)" .replace(",", "."))

    print()
    print("=" * 70)
    if problemas:
        print("  INTEGRIDAD: HAY PROBLEMAS")
        print("=" * 70)
        for p in problemas:
            print(f"  [X] {p}")
        print()
        print("  Los precios NO se pueden dar por buenos. Revisar "
              "logs\\cadena_*.log")
        return False

    if avisos:
        print("  INTEGRIDAD: OK CON AVISOS")
        print("=" * 70)
        for a in avisos:
            print(f"  [!] {a}")
        print()
        print("  Los precios se actualizaron, pero algun super trajo menos")
        print("  productos que ayer. Revisar si fue un cambio real del sitio.")
        return True

    print("  INTEGRIDAD: OK — los precios se actualizaron exitosamente")
    print("=" * 70)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sello", action="store_true",
                    help="solo guardar el sello, sin informe")
    args = ap.parse_args()

    antes = leer_sello()
    ahora = foto()

    exito = True
    if not args.sello:
        cambios = comparar(antes, ahora)
        problemas = integridad(ahora, antes)
        avisos = revisar_fuentes(antes, ahora)
        exito = imprimir(cambios, problemas, avisos, ahora, antes)

        LOGS.mkdir(exist_ok=True)
        salida = LOGS / f"changelog_{date.today():%Y%m%d}.json"
        salida.write_text(json.dumps({
            "fecha": ahora["fecha"],
            "comparado_con": (antes or {}).get("fecha"),
            "exito": exito,
            "problemas": problemas,
            "avisos": avisos,
            "cambios": cambios,
            "totales": {sid: {
                "con_stock": v["con_stock"],
                "con_descuento": v["con_descuento"],
                "total": v["total"],
            } for sid, v in ahora["supers"].items()},
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n  informe guardado: {salida.name}")

    # Guardar el sello SIEMPRE al final: la proxima corrida compara contra hoy.
    guardar = {"fecha": ahora["fecha"], "supers": {
        sid: {k: v[k] for k in ("total", "con_precio", "con_stock",
                                "con_descuento", "precios", "descuentos", "stock")}
        for sid, v in ahora["supers"].items()}}
    tmp = SELLO.with_suffix(".tmp")
    tmp.write_text(json.dumps(guardar, ensure_ascii=False), encoding="utf-8")
    tmp.replace(SELLO)
    return 0 if exito else 1


if __name__ == "__main__":
    sys.exit(main())
