"""Nivel 2 - Registro de alertas del dia.

Se corre DESPUES de la actualizacion diaria (lo llama actualizar.bat al final).
No manda nada a nadie: deja anotado en `alertas_enviadas` lo que HOY se
avisaria. Es el paso previo a Telegram y el que permite depurar: si algun dia
llega un mensaje raro, aca esta que lo disparo.

Que hace, en orden:
  1. Lee la fecha de la ultima foto del historial. Si no hay foto de hoy, NO
     registra nada: avisar sobre datos de ayer es mentir.
  2. Para cada usuario con campanita, llama a /api/alertas/pendientes (la
     regla vive en el server, no se duplica aca).
  3. Aplica el freno de dias_freno, guarda en alertas_enviadas y, si el
     producto efectivamente se avisa, actualiza notificaciones.ultimo_aviso.
  4. Avisa en el log si el historial tiene dias salteados.

Uso:
  python utils/avisos_diarios.py             (registra)
  python utils/avisos_diarios.py --simular   (muestra, no escribe)
  python utils/avisos_diarios.py --usuario raderlycampos
"""
import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "db" / "marketmax.db"
API = "http://127.0.0.1:3000"


def llamar(metodo, ruta, token=None, cuerpo=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(API + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def sesion_de(usuario):
    """Token para hablar con la API como ese usuario.

    Usa el codigo de acceso del config.txt, que es el unico atajo que existe
    sin conocer la contraseña. Si no hay codigo, el usuario se saltea con un
    aviso: no se le cambia la clave para entrar.
    """
    config = BASE_DIR / "para_raderlycampos" / "config.txt"
    if usuario == "raderlycampos" and config.exists():
        for linea in config.read_text(encoding="utf-8", errors="replace").splitlines():
            linea = linea.strip()
            if linea.upper().startswith("ACCESO="):
                codigo = linea.split("=", 1)[1].strip()
                d = llamar("POST", "/api/acceso", cuerpo={"codigo": codigo})
                return d.get("token")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true", help="no escribe nada")
    ap.add_argument("--usuario", help="solo un usuario")
    args = ap.parse_args()

    if not DB_FILE.exists():
        print(f"[ERROR] No existe la base: {DB_FILE}")
        return 1
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row

    # --- 1. foto del historial
    fila = con.execute("SELECT MAX(date) d FROM price_history").fetchone()
    foto = fila["d"] if fila else None
    if not foto:
        print("[ERROR] El historial de precios esta vacio: no hay contra que comparar.")
        con.close()
        return 1

    previa = con.execute(
        "SELECT MAX(date) d FROM price_history WHERE date < ?", (foto,)
    ).fetchone()["d"]
    print(f"foto del dia: {foto}   (anterior: {previa})")

    # --- usuarios con campanita
    sql = """SELECT DISTINCT u.id, u.username
             FROM users u JOIN notificaciones n ON n.user_id = u.id
             WHERE n.activo = 1"""
    params = []
    if args.usuario:
        sql += " AND u.username = ?"
        params.append(args.usuario)
    usuarios = con.execute(sql + " ORDER BY u.username", params).fetchall()

    if not usuarios:
        print("Nadie tiene la campanita puesta: no hay nada que registrar.")
        con.close()
        return 0

    unicos = {}
    for u in usuarios:
        token = sesion_de(u["username"])
        if not token:
            print(f"[AVISO] {u['username']}: sin codigo de acceso, se saltea.")
            continue
        try:
            d = llamar("GET", "/api/alertas/pendientes?forzar=1", token=token)
        except urllib.error.HTTPError as e:
            print(f"[AVISO] {u['username']}: la API respondio {e.code}, se saltea.")
            continue
        except URLError as e:
            print(f"[ERROR] No puedo llegar a {API}: {e}. El servidor esta arriba?")
            con.close()
            return 1

        if d.get("dias_sin_foto"):
            print(f"[AVISO] faltan {d['dias_sin_foto']} dia(s) de historial entre "
                  f"{previa} y {foto}: las bajas se miden contra una foto vieja.")

        # Freno, contra notificaciones.ultimo_aviso.
        frenos = {r["ean"]: (r["dias_freno"] or 7, r["ultimo_aviso"]) for r in con.execute(
            "SELECT ean, dias_freno, ultimo_aviso FROM notificaciones "
            "WHERE user_id = ? AND activo = 1",
            (u["id"],))}
        ahora = datetime.now(timezone.utc)
        avisados = []
        for it in d.get("items", []):
            dias, ultimo = frenos.get(it["ean"], (7, None))
            if ultimo:
                try:
                    desde = (ahora - datetime.fromisoformat(ultimo.replace("Z", "+00:00"))).days
                except ValueError:
                    desde = dias + 1
                if desde < dias:
                    continue
            avisados.append(it)

        print(f"\n{u['username']}: {d.get('total', 0)} cumplen la regla, "
              f"{len(avisados)} pasan el freno.")
        for it in avisados:
            if it.get("comparacion_vieja"):
                marca = " (comparacion dudosa: no hay foto de ayer)"
            else:
                marca = ""
            pct = f"{it['pct']:+.1f}%" if it.get("pct") is not None else "   -  "
            print(f"   {it['motivo']:<6} {pct:>7}  ${it['precio']:>10,.0f} "
                  f"{str(it.get('nombre') or it['ean'])[:44]:44} {it['store_id']}{marca}")

        unicos[u["username"]] = avisados

        if args.simular:
            continue
        ts = datetime.now(timezone.utc).isoformat()
        for it in avisados:
            con.execute("""
                INSERT OR IGNORE INTO alertas_enviadas
                  (user_id, ean, store_id, precio, agua_en)
                VALUES (?, ?, ?, ?, ?)
            """, (u["id"], it["ean"], it["store_id"], it["precio"], foto))
            if not it.get("comparacion_vieja"):
                # El freno SOLO se mueve cuando la comparacion fue limpia.
                # Si no, una foto rota silenciaria el producto una semana.
                con.execute("UPDATE notificaciones SET ultimo_aviso = ? "
                            "WHERE user_id = ? AND ean = ? AND activo = 1",
                            (ts, u["id"], it["ean"]))
        con.commit()

    total = sum(len(v) for v in unicos.values())
    if args.simular:
        print(f"\nSIMULACION: {total} aviso(s) sin registrar nada.")
    else:
        print(f"\n{total} aviso(s) registrados en alertas_enviadas para {foto}.")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
