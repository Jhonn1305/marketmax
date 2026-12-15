r"""exportar_usuarios_alertas.py - el archivo de hashes para el Worker (seccion 71).

El Worker de Cloudflare valida el codigo de acceso del paquete y, si es bueno,
guarda las alertas en `alertas_usuarios.json` del repo. Para validar necesita
saber el hash de cada usuario: lo lee de `usuarios_alertas.json`.

Este script arma ese archivo a partir de `users.access_hash` (la base local).
NO exporta los codigos (no se pueden: solo se guarda el sha256). Nunca imprime
ningun hash: el archivo lo tiene igual, pero el log no es lugar para eso.

Uso:
    python utils\exportar_usuarios_alertas.py            # muestra que haria
    python utils\exportar_usuarios_alertas.py --escribir # escribe el archivo

Se corre DESPUES de `db/generar_acceso.py <usuario>` (cuando cambia un
codigo). En Actions no hace falta: alla se lee el archivo del repo.
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
SALIDA = BASE / "usuarios_alertas.json"


def conectar():
    if not DB.exists():
        raise SystemExit(f"No existe la base: {DB}")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def armar():
    con = conectar()
    filas = con.execute(
        "SELECT username, access_hash FROM users ORDER BY username").fetchall()
    con.close()
    usuarios = {}
    sin_codigo = []
    for f in filas:
        h = (f["access_hash"] or "").strip().lower()
        if not h:
            sin_codigo.append(f["username"])
            continue
        # Tiene que ser sha256 hex de 64. Si algo raro hay en la base, no se
        # exporta: un hash roto deja al Worker rechazando al usuario en silencio.
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            print(f"[AVISO] {f['username']}: access_hash con forma rara, no se exporta")
            continue
        usuarios[f["username"]] = h
    return usuarios, sin_codigo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--escribir", action="store_true",
                    help="escribe usuarios_alertas.json en la raiz del repo")
    a = ap.parse_args()
    usuarios, sin_codigo = armar()
    print(f"usuarios con codigo: {len(usuarios)}")
    for u in usuarios:
        print(f"  {u}")
    if sin_codigo:
        print("sin codigo de acceso (no pueden subir alertas desde el paquete):")
        for u in sin_codigo:
            print(f"  {u}  -> generar con: python db\\generar_acceso.py {u}")
    if not a.escribir:
        print()
        print("Para escribir el archivo:  python utils\\exportar_usuarios_alertas.py --escribir")
        return 0
    datos = {
        "generado": datetime.now(timezone.utc).isoformat(),
        "nota": "sha256 de cada codigo de acceso; el Worker lo lee de aca",
        "usuarios": usuarios,
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    print(f"[OK] escrito {SALIDA.name} ({len(usuarios)} usuarios)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
