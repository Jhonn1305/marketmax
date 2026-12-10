"""verificar_frescura.py — ¿el catalogo de un super es de hoy?

Lo usa `.github/workflows/atomo_cola.yml` para decidir si commitea el JSONL
nuevo. Sin esto, un intento que trae datos viejos pisaria el catalogo bueno,
que es justo lo que la regla 8 de la cola quiere evitar.

Uso:
    python utils/verificar_frescura.py atomo
    python utils/verificar_frescura.py atomo --github     # escribe al $GITHUB_OUTPUT

Sale con 0 si es de hoy y tiene el minimo de productos; 1 si no.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

# super -> (archivo, minimo de filas). Los minimos son los mismos de db/load.py.
CATALOGOS = {
    "atomo": (BASE / "ATOMO" / "atomo_catalogo_v1.jsonl", 800),
}


def fecha_dato(archivo):
    """Fecha (YYYY-MM-DD, hora de Mendoza) del `scraped_at` del primer renglon."""
    if not archivo.exists():
        return None, 0
    n = 0
    ts = None
    try:
        with open(archivo, "r", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                n += 1
                if ts is None:
                    try:
                        ts = json.loads(ln).get("scraped_at")
                    except ValueError:
                        pass
    except OSError:
        return None, 0
    if not ts:
        return None, n
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None, n
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    # Mendoza es UTC-3 todo el año (no tiene horario de verano).
    return dt.astimezone(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d"), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("super", choices=sorted(CATALOGOS))
    ap.add_argument("--github", action="store_true",
                    help="ademas de imprimir, escribe 'frescos=...' en $GITHUB_OUTPUT")
    a = ap.parse_args()

    archivo, minimo = CATALOGOS[a.super]
    f, n = fecha_dato(archivo)
    hoy = datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")
    ok = (f == hoy) and n >= minimo

    print(f"{a.super}: datos={f or '(sin archivo)'} hoy={hoy} "
          f"productos={n} minimo={minimo} -> {'FRESCOS' if ok else 'NO frescos'}")

    if a.github:
        salida = os.environ.get("GITHUB_OUTPUT")
        if salida:
            with open(salida, "a", encoding="utf-8") as fh:
                fh.write(f"frescos={'true' if ok else 'false'}\n")
                fh.write(f"fecha={f or ''}\n")
                fh.write(f"productos={n}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
