r"""importar_alertas.py - pasa a la base lo que subio el paquete (seccion 71).

El paquete de mama sube sus alertas al Worker (worker/alertas), que las guarda
en `alertas_usuarios.json` del repo. Este script lee ese archivo y deja la
base como si mama hubiera marcado la campanita en la web:

  - crea el usuario si no existe (password_hash aleatorio que no se conoce:
    SOLO sirve para que las alertas tengan dueno, no para entrar; ella entra
    por el paquete, no por la web);
  - REEMPLAZA sus `notificaciones` por las del archivo (lo que saco en el
    paquete deja de avisar);
  - NO toca `watchlist` (los favoritos del paquete son otro tema) ni las
    `notificaciones` de los demas usuarios.

Se usa en dos lados:
  - `db/load.py` lo llama al final de la carga (en Actions la base nace de
    cero; sin esto no hay usuarios ni campanitas).
  - a mano en la PC: python utils\importar_alertas.py

Uso:
    python utils\importar_alertas.py            # importa
    python utils\importar_alertas.py --ver      # solo muestra
    python utils\importar_alertas.py --archivo otro.json
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB_DEFECTO = BASE / "db" / "marketmax.db"
ARCHIVO_DEFECTO = BASE / "alertas_usuarios.json"


def importar(con, ruta, ver=False, log=print):
    """Aplica `alertas_usuarios.json` a la base. Devuelve (usuarios, alertas)."""
    ruta = Path(ruta)
    if not ruta.exists():
        log(f"[SALTEADO] no existe {ruta.name}")
        return 0, 0
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log(f"[AVISO] {ruta.name} ilegible: {e}")
        return 0, 0
    usuarios = datos.get("usuarios") or {}
    ahora = datetime.now(timezone.utc).isoformat()
    n_usuarios = 0
    n_alertas = 0
    for nombre, info in usuarios.items():
        nombre = str(nombre).strip().lower()
        if not nombre:
            continue
        alertas = []
        for x in (info.get("alertas") or []):
            ean = str(x).strip()
            if ean.isdigit() and 6 <= len(ean) <= 14 and ean not in alertas:
                alertas.append(ean)
        fila = con.execute("SELECT id FROM users WHERE username = ?", (nombre,)).fetchone()
        if fila:
            uid = fila["id"] if isinstance(fila, sqlite3.Row) else fila[0]
        else:
            if ver:
                log(f"  [ver] crear usuario {nombre}")
                uid = -1
            else:
                # password_hash aleatorio e inutilizable: no es una cuenta para
                # entrar a la web, es solo el dueno de estas alertas.
                import secrets
                cur = con.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (nombre, "!alertas-" + secrets.token_hex(16), ahora))
                uid = cur.lastrowid
            n_usuarios += 1
        if uid != -1:
            if ver:
                conteo = len(alertas)
            else:
                # REEMPLAZA las de este usuario: si saco una campanita en el
                # paquete, tiene que dejar de avisar.
                con.execute("DELETE FROM notificaciones WHERE user_id = ?", (uid,))
                for ean in alertas:
                    con.execute(
                        "INSERT INTO notificaciones (user_id, ean, activo, umbral_pct, "
                        "dias_freno, creado_en) VALUES (?, ?, 1, 5, 7, ?)",
                        (uid, ean, ahora))
                conteo = len(alertas)
        else:
            conteo = len(alertas)
        n_alertas += conteo
        log(f"  {nombre}: {conteo} alerta(s)")
    if not ver:
        con.commit()
    return n_usuarios, n_alertas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archivo", default=str(ARCHIVO_DEFECTO))
    ap.add_argument("--ver", action="store_true", help="muestra sin escribir")
    ap.add_argument("--db", default=str(DB_DEFECTO))
    a = ap.parse_args()
    ruta = Path(a.archivo)
    if not ruta.exists():
        print(f"No existe {ruta}. Nada que importar.")
        return 0
    db = Path(a.db)
    if not db.exists():
        print(f"No existe la base {db}")
        return 1
    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    n_u, n_a = importar(con, ruta, ver=a.ver)
    con.close()
    print(f"[{'ver' if a.ver else 'OK'}] {n_u} usuario(s) nuevo(s), {n_a} alerta(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
