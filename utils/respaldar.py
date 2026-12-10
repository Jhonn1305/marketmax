"""respaldar.py — respaldo completo de MarketMax antes de un cambio grande.

HACE TRES COSAS, en este orden:

  1. CONSOLIDA la base (WAL checkpoint). SQLite deja los cambios recientes en
     `marketmax.db-wal`, un archivo aparte que hoy pesa MAS que la base (299 MB
     vs 228 MB). Copiar solo el `.db` mientras el servidor esta corriendo
     guarda una version vieja o, peor, una corrupta. `VACUUM INTO` escribe una
     copia consistente en un solo paso.

  2. GUARDEA lo que NO se puede regenerar:
       - la base (usuarios, favoritos, alertas, historial de precios)
       - config.json, config.txt (telefonos de cada persona)
       - las sesiones de los supers (jumbo_session.json, etc.)
       - sucursales.json, los JSONL de cada scraper
       - .env si existiera
     Los logs, dist/, build/ y __pycache__ NO van: se regeneran solos.

  3. ESCRIBE UN MANIFIESTO (que se guardo, que se salteo, cuanto pesa, sha256
     de cada archivo) para poder verificar el respaldo sin abrirlo.

Uso:
    python utils\\respaldar.py                    # a respaldos/AAAA-MM-DD_HHMM
    python utils\\respaldar.py --destino D:\\otro   # a otra carpeta
    python utils\\respaldar.py --comprimir         # ademas un .zip
    python utils\\respaldar.py --verificar RUTA    # comprueba un respaldo hecho

NO toca nada del proyecto: solo lee y escribe en la carpeta de destino.
"""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"

# Lo que hay que guardar SIEMPRE. Los que no existen simplemente se saltean.
CRITICOS = [
    "config.json",
    "config.txt",
    ".env",
    "sucursales.json",
    "requirements.txt",
    "JUMBO/jumbo_session.json",
    "VEA/vea_session.json",
    "CAFREFOUR/carrefour_sesion.json",
    "CARREFOUR/carrefour_sesion.json",
    "VEA/vea_catalogo_v4.jsonl",
    "COTO/coto_catalogo_v1.jsonl",
    "JUMBO/jumbo_catalogo_v1.jsonl",
    "CARREFOUR/carrefour_catalogo_v1.jsonl",
    "ATOMO/atomo_catalogo_v1.jsonl",
]

# Carpetas completas que se copian tal cual (despues de filtrar basura).
CARPETAS = ["db/history", "cliente", "exe", "scripts", "utils", "app"]

# Lo que NUNCA se copia: se regenera o es basura.
EXCLUIR_SUFIJOS = (".pyc", ".pyo", ".log", ".tmp", ".db-wal", ".db-shm")
EXCLUIR_NOMBRES = {"__pycache__", "node_modules", ".git", "dist", "build",
                   "respaldos", "tests"}


def sha256(ruta, bloque=1 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while True:
            b = f.read(bloque)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def consolidar_base(destino):
    """Copia la base CON los cambios del WAL, en una sola operacion.

    `VACUUM INTO` es lo que recomienda SQLite para un respaldo en vivo: escribe
    una base nueva y consistente sin bloquear al servidor. Copiar el archivo a
    mano perderia lo que todavia esta en el `-wal`.
    """
    if not DB.exists():
        return None
    destino = Path(destino)
    if destino.exists():
        destino.unlink()
    con = sqlite3.connect(str(DB))
    try:
        # Se fuerza el checkpoint para dejar el `.db` al dia antes de copiar.
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error:
        pass
    try:
        con.execute("VACUUM INTO ?", (str(destino),))
    finally:
        con.close()
    return destino


def copiar_arbol(origen, destino, inventario, salteados):
    """Copia una carpeta filtrando basura y anotando lo que se salteo.

    La clave del inventario sale de la ruta REAL del archivo
    (`item.relative_to(BASE)`), no de ir armando el camino: asi el manifiesto
    dice `db/history/x.gz` aunque en el respaldo se guarde aplanado como
    `db_history/x.gz`. El verificador prueba las dos formas.
    """
    destino.mkdir(parents=True, exist_ok=True)
    for item in sorted(origen.iterdir()):
        if item.name in EXCLUIR_NOMBRES:
            salteados.append(item.relative_to(BASE).as_posix() + "/ (excluido)")
            continue
        if item.is_dir():
            copiar_arbol(item, destino / item.name, inventario, salteados)
        else:
            if item.suffix.lower() in EXCLUIR_SUFIJOS:
                salteados.append(f"{item.relative_to(BASE).as_posix()} (temporal)")
                continue
            out = destino / item.name
            try:
                shutil.copy2(item, out)
                # Clave con `/` SIEMPRE, no el separador de Windows: si no, el
                # manifiesto y el verificador no se entienden entre sistemas.
                inventario[item.relative_to(BASE).as_posix()] = {
                    "bytes": out.stat().st_size, "sha256": sha256(out)}
            except OSError as e:
                salteados.append(f"{item.relative_to(BASE).as_posix()} (error: {e})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--destino", default=str(BASE / "respaldos"))
    ap.add_argument("--comprimir", action="store_true", help="ademas un .zip")
    ap.add_argument("--verificar", help="verifica un respaldo ya hecho")
    a = ap.parse_args()

    if a.verificar:
        return verificar(Path(a.verificar))

    sello = datetime.now().strftime("%Y-%m-%d_%H%M")
    destino = Path(a.destino) / sello
    if destino.exists():
        print(f"[ERROR] ya existe {destino}")
        return 1
    destino.mkdir(parents=True)

    print("=" * 62)
    print(f"RESPALDO DE MARKETMAX  {sello}")
    print(f"destino: {destino}")
    print("=" * 62)

    inventario = {}
    salteados = []

    # 1) La base, consolidada.
    print("\n[1/3] Base de datos...")
    db_out = destino / "marketmax.db"
    try:
        consolidar_base(db_out)
        n = db_out.stat().st_size
        inventario["db/marketmax.db"] = {"bytes": n, "sha256": sha256(db_out)}
        print(f"  marketmax.db  {n/1e6:.1f} MB  (WAL consolidado)")
        con = sqlite3.connect(f"file:{db_out}?mode=ro", uri=True)
        tablas = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        conteos = {}
        for t in ("products", "store_prices", "price_history", "users",
                  "watchlist", "notificaciones", "manual_products"):
            if t in tablas:
                conteos[t] = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        con.close()
        print("  contenido: " + " · ".join(f"{k}={v:,}" for k, v in conteos.items()))
    except (sqlite3.Error, OSError) as e:
        print(f"  [ERROR] no se pudo respaldar la base: {e}")
        return 1

    # 2) Archivos criticos.
    print("\n[2/3] Archivos criticos...")
    for rel in CRITICOS:
        p = BASE / rel
        if not p.exists():
            salteados.append(f"{rel} (no existe)")
            continue
        out = destino / Path(rel).name
        # Si hay dos con el mismo nombre (dos sesiones), se prefija la carpeta.
        if out.exists():
            out = destino / (Path(rel).parent.name + "_" + Path(rel).name)
        try:
            shutil.copy2(p, out)
            inventario[rel] = {"bytes": out.stat().st_size, "sha256": sha256(out)}
            print(f"  {rel:44} {out.stat().st_size/1e3:8.1f} kB")
        except OSError as e:
            salteados.append(f"{rel} (error: {e})")

    # 3) Carpetas de codigo y datos chicos.
    print("\n[3/3] Carpetas...")
    for rel in CARPETAS:
        p = BASE / rel
        if not p.exists():
            continue
        antes = len(inventario)
        copiar_arbol(p, destino / rel.replace("/", "_"), inventario, salteados)
        print(f"  {rel:44} {len(inventario) - antes:3} archivos")

    # Manifiesto.
    manifiesto = {
        "que": "respaldo de MarketMax antes de migrar a GitHub Actions",
        "cuando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sello": sello,
        "base_contiene": conteos if 'conteos' in dir() else {},
        "archivos": inventario,
        "salteados": salteados,
        "total_bytes": sum(v["bytes"] for v in inventario.values()),
    }
    mp = destino / "MANIFIESTO.json"
    mp.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1),
                  encoding="utf-8")

    total = manifiesto["total_bytes"]
    print("\n" + "=" * 62)
    print(f"LISTO: {len(inventario)} archivos, {total/1e6:.1f} MB")
    if salteados:
        print(f"  salteados: {len(salteados)}")
        for s in salteados[:10]:
            print("   -", s)
    print(f"  manifiesto: {mp}")

    if a.comprimir:
        zp = destino.with_suffix(".zip")
        print(f"\ncomprimiendo en {zp.name} ...")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in destino.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(destino.parent))
        print(f"  {zp.name}: {zp.stat().st_size/1e6:.1f} MB")
    return 0


def verificar(ruta):
    """Comprueba un respaldo contra su manifiesto (sha256 de cada archivo)."""
    mp = ruta / "MANIFIESTO.json"
    if not mp.exists():
        print(f"[ERROR] {ruta} no tiene MANIFIESTO.json")
        return 1
    m = json.loads(mp.read_text(encoding="utf-8"))
    print(f"respaldo del {m['cuando']} · {len(m['archivos'])} archivos")

    malos = faltan = 0
    for rel, info in m["archivos"].items():
        # Las claves del manifiesto traen el separador nativo de Windows
        # (`db\history\x.gz`). Se normaliza a `/` antes de armar los candidatos:
        # sin esto el verificador decia FALTA sobre archivos que si estaban.
        rel_norm = rel.replace("\\", "/")
        partes = rel_norm.split("/")
        cand = [ruta / rel_norm]
        # Cada carpeta del camino puede venir aplanada con `_`:
        #   db/history/x.gz -> db_history/x.gz, db/history_x.gz, db_history_x.gz
        for i in range(len(partes) - 1, 0, -1):
            cand.append(ruta / ("_".join(partes[:i]) + "/" + "/".join(partes[i:])))
            cand.append(ruta / ("_".join(partes[:-1]) + "_" + partes[-1]))
        cand.append(ruta / partes[-1])
        p = next((c for c in cand if c.exists()), None)
        if p is None:
            print(f"  FALTA     {rel}")
            faltan += 1
            continue
        if p.stat().st_size != info["bytes"] or sha256(p) != info["sha256"]:
            print(f"  DISTINTO  {rel}")
            malos += 1

    print(f"\n{'OK' if not (malos or faltan) else 'CON PROBLEMAS'}: "
          f"{len(m['archivos']) - malos - faltan} ok, {malos} distintos, {faltan} faltantes")
    return 0 if not (malos or faltan) else 1


if __name__ == "__main__":
    sys.exit(main())
