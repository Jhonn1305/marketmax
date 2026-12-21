"""Agente maestro de sincronización: jala el buzón del Worker y aplica a SQLite.

Se ejecuta en la PC maestra (una pasada, o con --loop). No guarda códigos de
acceso en la base ni los imprime. Los eventos de estado quedan en `sync_state`;
`favoritos` y `alertas` también se reflejan en las tablas históricas.
"""
from __future__ import annotations

import argparse
import json
import os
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
        total_aplicados = total_espejados = total_ack = 0
        for username, codigo in sorted(codigos.items()):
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
