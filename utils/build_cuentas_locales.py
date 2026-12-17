"""Crea cuentas.json local con contraseñas verificables y datos de cada cuenta.

Lee la base en modo solo lectura y acceso.txt sin imprimir credenciales. El
archivo de salida queda junto a MarketMax.exe y se mueve con la carpeta. Si el
archivo ya existe no se pisa: conserva lo que las personas hayan guardado.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from cliente.marketmax import nueva_clave  # noqa: E402


def leer_acceso(archivo, usuario):
    try:
        for linea in Path(archivo).read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            valor = linea.split("=", 1)[1].strip() if "=" in linea else linea
            if valor.lower().startswith(usuario.lower() + "-"):
                return valor
    except OSError:
        pass
    return None


def leer_worker(archivo):
    try:
        url = Path(archivo).read_text(encoding="utf-8").strip().rstrip("/")
        return url if url.startswith("https://") else ""
    except OSError:
        return ""


def completar_config(salida, acceso, worker):
    """Agrega URL y códigos al JSON local sin tocar cuentas ni contraseñas."""
    salida = Path(salida)
    datos = json.loads(salida.read_text(encoding="utf-8"))
    cfg = datos.setdefault("config", {})
    url = leer_worker(worker)
    if url:
        cfg["worker_url"] = url
    accesos = cfg.setdefault("accesos", {})
    for nombre in datos.get("accounts", {}):
        codigo = leer_acceso(acceso, nombre)
        if codigo:
            accesos[nombre] = codigo
    temporal = salida.with_name(salida.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(salida)
    return datos


def crear_cuentas(db, acceso, worker=None):
    con = sqlite3.connect(f"file:{Path(db)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cuentas = {"version": 1, "accounts": {}, "sessions": {},
               "config": {"worker_url": leer_worker(worker) if worker else "",
                          "accesos": {}}}
    try:
        for u in con.execute("SELECT id, username FROM users ORDER BY id"):
            uid = u["id"]
            nombre = u["username"]
            clave = leer_acceso(acceso, nombre)
            if not clave:
                raise ValueError("Falta el código de acceso de " + nombre)
            filas = [dict(r) for r in con.execute(
                "SELECT ean, list_name, note, created_at FROM watchlist WHERE user_id = ?",
                (uid,))]
            favoritos = {}
            for r in filas:
                favoritos[str(r["ean"])] = r.get("list_name") or "Favoritos"
            alertas = [r[0] for r in con.execute(
                "SELECT ean FROM notificaciones WHERE user_id = ? AND activo = 1",
                (uid,))]
            estado = {
                "favoritos": favoritos,
                "alertas": alertas,
                "manuales": [],
                "locales": [],
                "config": {"en_rankings": True, "en_comparaciones": True, "ocultos": False},
                "compras": [],
                "bandeja": [],
                "listas_vacias": [],
                "inv_super": {},
                "carrito": [],
            }
            cuentas["accounts"][nombre] = {**nueva_clave(clave, nombre), "estado": estado}
            cuentas["config"]["accesos"][nombre] = clave
    finally:
        con.close()
    return cuentas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(BASE / "db" / "marketmax.db"))
    ap.add_argument("--acceso", default=str(BASE / "acceso.txt"))
    ap.add_argument("--worker", default=str(BASE / "worker_url.txt"))
    ap.add_argument("--salida", default=str(BASE / "dist" / "cuentas.json"))
    a = ap.parse_args()
    salida = Path(a.salida)
    try:
        if salida.exists():
            cuentas = completar_config(salida, a.acceso, a.worker)
            print(f"[OK] {salida.name} conserva sus cuentas; configuración local al día")
            return 0
        cuentas = crear_cuentas(a.db, a.acceso, a.worker)
    except (OSError, sqlite3.Error, ValueError) as e:
        print(f"[ERROR] no se pudo crear {salida.name}: {e}")
        return 1
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(cuentas, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[OK] {salida.name}: {len(cuentas['accounts'])} cuentas locales")
    return 0


if __name__ == "__main__":
    sys.exit(main())
