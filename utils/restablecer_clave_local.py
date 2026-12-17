"""Restablece localmente la contraseña de una cuenta de cuentas.json.

Uso:
  python utils\\restablecer_clave_local.py --carpeta dist\\paquete-juanserra --usuario juanserra

La contraseña se escribe de forma oculta, dos veces. Conserva los datos de la
cuenta y cierra todas sus sesiones. No requiere la contraseña anterior.
"""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from cliente.marketmax import nueva_clave  # noqa: E402


def restablecer(carpeta, usuario, nueva):
    if len(nueva) < 8:
        raise ValueError("La contraseña nueva debe tener al menos 8 caracteres.")
    if len(nueva) > 200:
        raise ValueError("La contraseña nueva es demasiado larga.")
    ruta = Path(carpeta) / "cuentas.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"No existe {ruta}. Abrí primero el paquete de esa carpeta.") from None
    cuentas = datos.get("accounts") if isinstance(datos, dict) else None
    if not isinstance(cuentas, dict):
        raise ValueError("cuentas.json no tiene cuentas válidas.")
    pedido = str(usuario or "").strip().lower()
    nombre = next((n for n in cuentas if str(n).lower() == pedido), None)
    if not nombre:
        raise ValueError("No existe la cuenta indicada en esa carpeta.")
    cuentas[nombre].update(nueva_clave(str(nueva), nombre))
    datos["sessions"] = {
        k: v for k, v in (datos.get("sessions") or {}).items()
        if v.get("usuario") != nombre
    }
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporal, ruta)
    return nombre


def main(argv=None):
    ap = argparse.ArgumentParser(description="Restablece una contraseña local")
    ap.add_argument("--carpeta", required=True,
                    help="carpeta extraída que contiene cuentas.json")
    ap.add_argument("--usuario", default="juanserra")
    a = ap.parse_args(argv)
    carpeta = Path(a.carpeta)
    if not (carpeta / "cuentas.json").exists():
        print(f"[ERROR] No encontré {carpeta / 'cuentas.json'}")
        print("Abrí primero el paquete de esa carpeta o indicá la carpeta correcta.")
        return 1
    try:
        nueva = getpass.getpass("Nueva contraseña (no se muestra): ")
        repetir = getpass.getpass("Repetir contraseña nueva: ")
        if nueva != repetir:
            raise ValueError("Las contraseñas no coinciden.")
        nombre = restablecer(carpeta, a.usuario, nueva)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as e:
        print(f"[ERROR] {e}")
        return 1
    print(f"[OK] Contraseña restablecida para {nombre}.")
    print("Sus datos se conservaron y se cerraron sus sesiones abiertas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
