"""resumen_final.py — decide si la corrida de Actions está bien de verdad.

POR QUÉ EXISTE
La primera corrida completa en Actions (10/12) salió **VERDE** con
`build_paquete.py` y `avisos_diarios.py` los dos rotos (`no such table: users`),
porque cada etapa lleva `continue-on-error` para que un súper caído no frene el
resto. El verde escondía dos errores.

Es el mismo "OK con 0 filas" de la sección 27 del estado del proyecto: **salir
con 0 no significa que sirvió**. Este script lee lo que cada etapa dejó escrito
y decide al final.

QUÉ MIRA
  1. Que la base exista y tenga productos.
  2. Que el diagnóstico de la cadena exista y qué etapas fallaron.
  3. Que estén los archivos que arman las etapas de abajo.

UN FALLO CONOCIDO NO CUENTA: Átomo se bloquea desde las IPs de datacenter de
Actions. Eso está previsto (tiene su propia cola horaria) y no rompe la corrida.

Uso:
    python utils/resumen_final.py
Sale con 0 si está todo bien, 1 si algo se rompió de verdad.
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
LOGS = BASE / "logs"
HISTORY = BASE / "db" / "history" / "price_history.jsonl.gz"
PAQUETE = BASE / "dist" / "marketmax-paquete.zip"

# Estos fallos están previstos desde Actions y no rompen nada.
ESPERADOS = {
    "atomo": "bloqueo de IP desde Actions (la cola horaria lo cubre)",
}


def main():
    print("=== resumen de la corrida ===")
    problemas = []

    # 1. La base.
    if not DB.exists():
        print("  FALLO no se creó db/marketmax.db")
        problemas.append("no hay base")
        n_productos = 0
    else:
        import sqlite3
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        try:
            n_productos = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            n_precios = con.execute("SELECT COUNT(*) FROM store_prices").fetchone()[0]
            tablas = {r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            con.close()
        print(f"  base: {n_productos:,} productos · {n_precios:,} precios "
              f"· {len(tablas)} tablas")
        if n_productos < 1000:
            print(f"  FALLO la base quedó casi vacía ({n_productos} productos)")
            problemas.append(f"base con {n_productos} productos")
        if "users" not in tablas:
            print("  FALLO falta la tabla users (esquema incompleto)")
            problemas.append("falta users")

    # 2. El diagnóstico de la cadena.
    diags = sorted(LOGS.glob("cadena_*.json"), key=lambda p: p.stat().st_mtime)
    if not diags:
        print("  FALLO la cadena no dejó diagnóstico en logs/")
        problemas.append("sin diagnóstico de la cadena")
    else:
        d = json.loads(diags[-1].read_text(encoding="utf-8"))
        print(f"--- etapas de la cadena ({diags[-1].name}) ---")
        rotas = []
        for e in d.get("etapas", []):
            marca = "OK   " if e.get("ok") else "FALLO"
            print(f"  {marca} {e['nombre']:18} {e.get('duracion_s', 0):7.1f}s")
            if not e.get("ok"):
                rotas.append(e["nombre"])
        for r in rotas:
            if r in ESPERADOS:
                print(f"  ({r}: {ESPERADOS[r]})")
            else:
                problemas.append(f"etapa rota: {r}")

    # 3. Los archivos de las etapas de abajo.
    for f, nombre in ((HISTORY, "historial"), (PAQUETE, "paquete de datos")):
        if f.exists():
            mb = f.stat().st_size / 1e6
            print(f"  OK    {f.relative_to(BASE)} ({mb:.1f} MB)")
        else:
            # El historial y el paquete son opcionales si se corrió con
            # solo_scraping; el workflow ya no llama a este script en ese caso.
            print(f"  FALTA {f.relative_to(BASE)}")
            problemas.append(f"falta {nombre}")

    print()
    if problemas:
        for p in problemas:
            print(f"::error::{p}")
        print("=== la corrida terminó con problemas de verdad (ver arriba) ===")
        return 1
    print("=== todo bien ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
