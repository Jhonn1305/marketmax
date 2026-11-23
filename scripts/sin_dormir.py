"""sin_dormir.py — impide que Windows suspenda la PC mientras corre la actualizacion.

El scrape completo tarda ~15 minutos. La PC se suspende a los 30 min de
inactividad, pero las corridas diarias morian a los 2-4 minutos con
0xC000013A y el historial de precios se quedaba congelado.

`SetThreadExecutionState` ata el pedido al HILO que lo llama: si lo pidiera un
proceso auxiliar, moriria con el. Por eso este script queda vivo mientras dure
la actualizacion.

Uso:
    python scripts\\sin_dormir.py --archivo logs\\actualizando.lock

Sale solo cuando el archivo marcador desaparece (actualizar.bat lo crea al
empezar y lo borra al terminar), o a las 3 horas por las dudas.

Vigilar un archivo y no un PID es a proposito: averiguar el PID del cmd desde
un .bat es fragil y especifico de cada Windows.
"""
import ctypes
import sys
import time
from pathlib import Path

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
MAX_SEGUNDOS = 3 * 60 * 60


def dormir_impedido(activar):
    """Pide a Windows que no suspenda. False = no soportado."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if activar else 0)
        )
        return True
    except Exception:
        return False


def main():
    args = sys.argv[1:]
    if "--archivo" not in args:
        print("uso: sin_dormir.py --archivo <ruta>")
        return 1
    try:
        marcador = Path(args[args.index("--archivo") + 1])
    except IndexError:
        print("uso: sin_dormir.py --archivo <ruta>")
        return 1

    if not dormir_impedido(True):
        print("[sin_dormir] No pude bloquear la suspension.", flush=True)
        return 1

    print(f"[sin_dormir] PC despierta mientras exista {marcador.name}", flush=True)

    t0 = time.time()
    try:
        while marcador.exists() and time.time() - t0 < MAX_SEGUNDOS:
            # Se renueva cada 30s: por si Windows ignora el flag continuo.
            dormir_impedido(True)
            time.sleep(30)
    finally:
        dormir_impedido(False)
        print("[sin_dormir] fin: la PC puede volver a suspenderse", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
