"""importar_alertas_pc.py — carga las alertas de la PC de mamá en la base.

QUÉ PROBLEMA RESUELVE
En el paquete (MarketMax.html abierto como archivo) la campanita se guarda en
el localStorage del navegador: `mm_local_alertas`. NADA la manda al servidor,
así que `avisos_diarios.py` (que lee `notificaciones` de la base) no sabe que
ella puso una alerta y Telegram nunca avisa.

CÓMO
1. En la PC de mamá: 🔔 Alertas → "📤 Exportar alertas para Telegram".
   Se baja un archivo `marketmax-alertas-YYYY-MM-DD.json`:
     { "formato": "marketmax-alertas", "usuario": "raderlycampos",
       "alertas": [ {"ean": "..."}, ... ] }
2. Acá:  python utils/importar_alertas_pc.py marketmax-alertas-2026-12-14.json
   Las inserta en `notificaciones` para ese usuario (las que faltaban).
   Con --reemplazar, borra las que ese usuario tenía en la base y deja
   EXACTAMENTE las del archivo.
3. La corrida diaria (`avisos_diarios.py` → `enviar_telegram.py`) ya las ve.

USO
    python utils/importar_alertas_pc.py archivo.json
    python utils/importar_alertas_pc.py archivo.json --usuario juanserra
    python utils/importar_alertas_pc.py archivo.json --reemplazar
    python utils/importar_alertas_pc.py archivo.json --simular
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
DB = Path(os.environ.get("MARKETMAX_DB")) if os.environ.get("MARKETMAX_DB") \
    else BASE / "db" / "marketmax.db"


def main():
    ap = argparse.ArgumentParser(description="Importa alertas exportadas de la PC de mamá.")
    ap.add_argument("archivo", help="marketmax-alertas-*.json")
    ap.add_argument("--usuario", help="usuario destino (si no, el del archivo)")
    ap.add_argument("--reemplazar", action="store_true",
                    help="borra las alertas actuales de ese usuario y deja las del archivo")
    ap.add_argument("--simular", action="store_true", help="muestra, no escribe")
    a = ap.parse_args()

    archivo = Path(a.archivo)
    if not archivo.exists():
        print(f"[ERROR] no existe: {archivo}")
        return 1
    try:
        d = json.loads(archivo.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"[ERROR] el archivo no es JSON: {e}")
        return 1
    if d.get("formato") != "marketmax-alertas":
        print("[ERROR] no parece un archivo de alertas de MarketMax "
              f"(formato={d.get('formato')!r}).")
        return 1
    eans = [str(x.get("ean")) for x in (d.get("alertas") or []) if x.get("ean")]
    if not eans:
        print("El archivo no trae alertas.")
        return 0

    usuario = a.usuario or d.get("usuario") or d.get("perfil")
    if not usuario:
        print("[ERROR] no sé para qué usuario importar: el archivo no lo dice. "
              "Pasalo con --usuario.")
        return 1

    if not DB.exists():
        print(f"[ERROR] no existe la base: {DB}")
        return 1
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    u = con.execute("SELECT id, username FROM users WHERE username = ?", (usuario,)).fetchone()
    if not u:
        print(f"[ERROR] no existe el usuario {usuario!r} en la base.")
        con.close()
        return 1
    uid = u["id"]

    actuales = {r[0] for r in con.execute(
        "SELECT ean FROM notificaciones WHERE user_id = ? AND activo = 1", (uid,))}
    nuevas = [e for e in eans if e not in actuales]
    print(f"usuario: {usuario}   en el archivo: {len(eans)}   "
          f"ya estaban: {len(eans) - len(nuevas)}   nuevas: {len(nuevas)}")
    if a.simular:
        for e in nuevas[:20]:
            print(f"   + {e}")
        print(f"\nSIMULACIÓN: no se escribió nada. ({len(nuevas)} se agregarían)")
        con.close()
        return 0

    ts = datetime.now(timezone.utc).isoformat()
    if a.reemplazar:
        con.execute("DELETE FROM notificaciones WHERE user_id = ?", (uid,))
        print(f"  se borraron las alertas que tenía {usuario}")
    hechas = 0
    for e in eans:
        con.execute("""
            INSERT INTO notificaciones (user_id, ean, activo, umbral_pct, dias_freno,
                                        ultimo_aviso, creado_en)
            VALUES (?, ?, 1, 5, 7, NULL, ?)
            ON CONFLICT(user_id, ean) DO UPDATE SET activo = 1
        """, (uid, e, ts))
        hechas += 1
    con.commit()
    con.close()
    print(f"\n{hechas} alerta(s) cargadas para {usuario}. "
          "La próxima corrida diaria ya las tiene en cuenta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
