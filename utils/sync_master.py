"""Agente maestro de sincronización: jala el buzón del Worker y aplica a SQLite.

Se ejecuta en la PC maestra (una pasada, o con --loop). No guarda códigos de
acceso en la base ni los imprime. Los eventos de estado quedan en `sync_state`;
`favoritos` y `alertas` también se reflejan en las tablas históricas.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = Path(os.environ.get("MARKETMAX_DB") or (BASE / "db" / "marketmax.db"))
ACCESO = BASE / "acceso.txt"
WORKER = BASE / "worker_url.txt"


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def leer_codigos() -> dict[str, str]:
    """Códigos vigentes de la app; `acceso.txt` queda como último respaldo."""
    candidatos = []
    if os.environ.get("MM_CUENTAS_JSON"):
        candidatos.append(Path(os.environ["MM_CUENTAS_JSON"]))
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidatos.append(Path(appdata) / "MarketMax" / "data" / "cuentas.json")
    for ruta in candidatos:
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
            acc = (d.get("config") or {}).get("accesos") or {}
            out = {str(u).lower(): str(c) for u, c in acc.items() if c}
            if out:
                return out
        except (OSError, ValueError, TypeError):
            pass
    out: dict[str, str] = {}
    try:
        for linea in ACCESO.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            valor = linea.split("=", 1)[1].strip() if "=" in linea else linea
            if "-" not in valor:
                continue
            usuario = valor.split("-", 1)[0].strip().lower()
            if usuario:
                out[usuario] = valor
    except OSError:
        pass
    return out


def worker_url() -> str:
    try:
        u = WORKER.read_text(encoding="utf-8").strip()
        if u.startswith("http"):
            return u.rstrip("/")
    except OSError:
        pass
    return ""


ROSTER_URL = "https://raw.githubusercontent.com/Jhonn1305/marketmax/master/usuarios_alertas.json"


def hashes_remotos() -> dict[str, str]:
    try:
        req = urllib.request.Request(ROSTER_URL, headers={"User-Agent": "MarketMaxMaster/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8"))
        return {str(k).lower(): str(v) for k, v in (d.get("usuarios") or {}).items()
                if isinstance(v, str) and len(v) == 64}
    except Exception:
        return {}


def asegurar_usuario(con: sqlite3.Connection, username: str, access_hash=None):
    """Crea en SQLite la cuenta local nueva que ya existe en el padrón remoto."""
    username = str(username or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9._]{3,32}", username):
        return None
    uid = user_id(con, username)
    if uid is not None:
        if access_hash:
            try:
                fila = con.execute("SELECT access_hash FROM users WHERE id=?", (uid,)).fetchone()
                if fila and not fila[0]:
                    con.execute("UPDATE users SET access_hash=? WHERE id=?", (access_hash, uid))
                    con.commit()
            except sqlite3.Error:
                pass
        return uid
    try:
        con.execute(
            "INSERT INTO users(username, password_hash, created_at, access_hash) VALUES (?,?,?,?)",
            (username, "!cuenta-local", ahora(), access_hash),
        )
        con.commit()
    except sqlite3.Error:
        pass
    return user_id(con, username)


def post_json(url: str, cuerpo: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "MarketMaxMaster/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            txt = r.read().decode("utf-8", "replace")
            return r.status, json.loads(txt) if txt.strip() else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try: d = json.loads(txt) if txt.strip() else {}
        except Exception: d = {"error": txt[:200]}
        return e.code, d
    except Exception as e:
        return 0, {"error": str(e)}


def asegurar_tablas(con: sqlite3.Connection) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS sync_state (
        username TEXT NOT NULL, key TEXT NOT NULL, value_json TEXT,
        client_ts TEXT, event_id TEXT, updated_at TEXT NOT NULL,
        PRIMARY KEY (username, key))""")
    con.execute("""CREATE TABLE IF NOT EXISTS sync_events (
        event_id TEXT PRIMARY KEY, username TEXT NOT NULL, entity_id TEXT,
        payload_json TEXT, client_ts TEXT, received_at TEXT, applied_at TEXT)""")
    con.commit()


def user_id(con: sqlite3.Connection, username: str):
    try:
        r = con.execute("SELECT id FROM users WHERE lower(username)=lower(?)", (username,)).fetchone()
        return r[0] if r else None
    except sqlite3.Error:
        return None


def aplicar_favoritos(con: sqlite3.Connection, username: str, favoritos) -> bool:
    uid = user_id(con, username)
    if uid is None or not isinstance(favoritos, dict):
        return False
    try:
        previos = {
            (str(r[0]), str(r[1])): (r[2], r[3])
            for r in con.execute("SELECT ean, list_name, note, created_at FROM watchlist WHERE user_id=?", (uid,))
        }
        con.execute("DELETE FROM watchlist WHERE user_id=?", (uid,))
        for ean0, lista0 in favoritos.items():
            ean = str(ean0)
            if not (6 <= len(ean) <= 14 and ean.isdigit()):
                continue
            lista = str(lista0 or "Favoritos")[:80]
            note, created = previos.get((ean, lista), (None, ahora()))
            con.execute(
                "INSERT OR REPLACE INTO watchlist (user_id, ean, list_name, note, created_at) VALUES (?,?,?,?,?)",
                (uid, ean, lista, note, created),
            )
        return True
    except sqlite3.Error:
        return False


def aplicar_alertas(con: sqlite3.Connection, username: str, alertas) -> bool:
    uid = user_id(con, username)
    if uid is None or not isinstance(alertas, list):
        return False
    try:
        previos = {
            str(r[0]): r[1:] for r in con.execute(
                "SELECT ean, umbral_pct, dias_freno, ultimo_aviso, creado_en FROM notificaciones WHERE user_id=?",
                (uid,),
            )
        }
        con.execute("DELETE FROM notificaciones WHERE user_id=?", (uid,))
        vistos = set()
        for ean0 in alertas:
            ean = str(ean0)
            if not (6 <= len(ean) <= 14 and ean.isdigit()) or ean in vistos:
                continue
            vistos.add(ean)
            umbral, dias, ultimo, creado = previos.get(ean, (5, 7, None, ahora()))
            con.execute(
                "INSERT OR REPLACE INTO notificaciones (user_id, ean, activo, umbral_pct, dias_freno, ultimo_aviso, creado_en) VALUES (?,?,?,?,?,?,?)",
                (uid, ean, 1, umbral, dias, ultimo, creado),
            )
        return True
    except sqlite3.Error:
        return False


def aplicar(con: sqlite3.Connection, username: str, ev: dict) -> tuple[bool, bool]:
    """Devuelve (aplicado, espejado)."""
    eid = str(ev.get("event_id") or "")
    if not eid:
        return False, False
    key = str(ev.get("entity_id") or "")
    payload = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}
    value = None if ev.get("op") == "delete" else payload.get("value")
    ts = str(ev.get("client_ts") or ev.get("received_at") or ahora())
    con.execute(
        "INSERT OR IGNORE INTO sync_events (event_id, username, entity_id, payload_json, client_ts, received_at, applied_at) VALUES (?,?,?,?,?,?,?)",
        (eid, username, key, json.dumps(payload, ensure_ascii=False),
         str(ev.get("client_ts") or ""), str(ev.get("received_at") or ""), ahora()),
    )
    if ev.get("op") == "delete":
        con.execute("DELETE FROM sync_state WHERE username=? AND key=?", (username, key))
    else:
        con.execute(
            "INSERT INTO sync_state (username, key, value_json, client_ts, event_id, updated_at) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(username,key) DO UPDATE SET value_json=excluded.value_json, client_ts=excluded.client_ts, "
            "event_id=excluded.event_id, updated_at=excluded.updated_at",
            (username, key, json.dumps(value, ensure_ascii=False), ts, eid, ahora()),
        )
    espejado = False
    if key == "favoritos" and value is not None:
        espejado = aplicar_favoritos(con, username, value)
    elif key == "alertas" and value is not None:
        espejado = aplicar_alertas(con, username, value)
    return True, espejado


def una_pasada() -> int:
    base = worker_url()
    if not base:
        print("[sync] falta worker_url.txt")
        return 2
    codigos = leer_codigos()
    if not codigos:
        print("[sync] no hay códigos en acceso.txt")
        return 2
    con = sqlite3.connect(str(DB), timeout=30)
    try:
        asegurar_tablas(con)
        # El padrón remoto de hashes es la lista de cuentas canónicas. Las
        # cuentas creadas en otros portables aparecen acá y se crean en SQLite.
        hashes = hashes_remotos()
        for u, h in hashes.items():
            asegurar_usuario(con, u, h)
        con.commit()
        maestro_usuario = "juanserra" if "juanserra" in codigos else next(iter(codigos))
        maestro_codigo = codigos[maestro_usuario]
        st, d = post_json(base + "/sync/pull", {
            "codigo": maestro_codigo, "limite": 200, "todas": True})
        if st == 200 and d.get("ok") and d.get("todas") is True:
            eventos = d.get("events") or []
            ack_items = []
            aplicados = espejados = 0
            for ev in eventos:
                username = str(ev.get("account_id") or ev.get("usuario") or "").strip().lower()
                if not username:
                    continue
                asegurar_usuario(con, username, hashes.get(username))
                ok, esp = aplicar(con, username, ev)
                if ok:
                    aplicados += 1
                    if esp:
                        espejados += 1
                    ack_items.append({"usuario": username, "id": ev.get("event_id")})
            con.commit()
            ack_ok = True
            if ack_items:
                sta, da = post_json(base + "/sync/ack", {
                    "codigo": maestro_codigo, "todas": True, "items": ack_items})
                ack_ok = sta == 200 and bool(da.get("ok"))
                if not ack_ok:
                    print(f"[sync] ack maestro HTTP {sta} {str(da.get('error', ''))[:120]}")
            print(f"[sync] maestro: {aplicados} eventos aplicados, "
                  f"{espejados} espejados, {len(ack_items) if ack_ok else 0} confirmados")
            return 0
        total_aplicados = total_espejados = total_ack = 0
        for username, codigo in sorted(codigos.items()):
            asegurar_usuario(con, username, hashes.get(username))
            st, d = post_json(base + "/sync/pull", {"codigo": codigo, "limite": 200})
            if st != 200 or not d.get("ok"):
                print(f"[sync] {username}: pull HTTP {st} {str(d.get('error', ''))[:120]}")
                continue
            eventos = d.get("events") or []
            if not eventos:
                continue
            ids = []
            aplicados = espejados = 0
            for ev in eventos:
                ok, esp = aplicar(con, username, ev)
                if ok:
                    aplicados += 1
                    if esp:
                        espejados += 1
                    ids.append(ev["event_id"])
            con.commit()
            sta, da = post_json(base + "/sync/ack", {"codigo": codigo, "ids": ids})
            if sta == 200 and da.get("ok"):
                total_ack += len(ids)
            else:
                print(f"[sync] {username}: ack HTTP {sta} {str(da.get('error', ''))[:120]}")
            total_aplicados += aplicados
            total_espejados += espejados
            print(f"[sync] {username}: {aplicados} eventos aplicados, {espejados} espejados")
        if total_aplicados:
            print(f"[sync] total: {total_aplicados} aplicados, {total_espejados} espejados, {total_ack} confirmados")
        return 0
    finally:
        con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true", help="repite cada 5 minutos")
    ap.add_argument("--intervalo", type=int, default=300)
    a = ap.parse_args()
    if not a.loop:
        return una_pasada()
    while True:
        try:
            una_pasada()
        except Exception as e:
            print(f"[sync] error: {type(e).__name__}: {e}")
        time.sleep(max(30, a.intervalo))


if __name__ == "__main__":
    sys.exit(main())
