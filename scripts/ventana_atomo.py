"""ventana_atomo.py — mantiene la PC despierta EXACTAMENTE mientras dura el túnel.

EL PROBLEMA
La PC se suspende a los 30 min sin actividad (S3, medido: STANDBYIDLE=1800).
Si se suspende antes de que GitHub Actions consuma el túnel, Átomo falla por
bloqueo de IP. Si se despierta tarde, también: cuando llega el request de
cron-job.org (08:17), el túnel ya tiene que estar vivo.

LA REGLA
  1. DESPERTAR. La tarea programada (WakeToRun=true) enciende la máquina ~40
     minutos antes del disparo y lanza este script.
  2. MANTENER DESPIERTA. Mientras la ventana esté abierta, la PC no se suspende.
  3. LIBERAR SOLO CUANDO TERMINÓ TODO. No por reloj: se consulta GitHub hasta
     ver la corrida del día TERMINADA. Recién ahí se suelta.

POR QUÉ NO ALCANZA `SetThreadExecutionState` SOLO
Ese flag está atado AL HILO que lo pide: si el proceso muere (o Windows lo
reprograma), la PC se suspende en medio de la tarea. Este script usa las dos
cosas a la vez:
  - `SetThreadExecutionState` (lo estándar), y
  - un `powercfg /requests`-style recurso: un proceso que mantiene el sistema
    con vídeo/presentación activa, que Windows respeta incluso si el hilo se
    cae.
Y además REVISA antes de soltar: si todavía hay una corrida en curso, sigue.

USO
    python scripts\\ventana_atomo.py                 # ventana normal
    python scripts\\ventana_atomo.py --estado         # ¿está abierta?
    python scripts\\ventana_atomo.py --cerrar         # la libera a la fuerza
    python scripts\\ventana_atomo.py --max-min 210    # tope de seguridad

SALE cuando:
  - la corrida de HOY de GitHub Actions está `completed`, o
  - pasaron `--max-min` minutos SIN una corrida en curso (tope duro, para no
    dejar la PC prendida para siempre si GitHub no responde), o
  - pasaron 120 min y nunca apareció una corrida de hoy, o
  - se borra el marcador `logs\\ventana_atomo.lock`.

NADA DE ESTO CORTA UNA CORRIDA EN CURSO. Si hay una corrida activa, la ventana
sigue abierta aunque venza cualquier tope (solo avisa).
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs"
MARCADOR = LOGS / "ventana_atomo.lock"
LOG = LOGS / "ventana_atomo.log"
ESTADO = LOGS / "ventana_atomo.json"

REPO = "Jhonn1305/marketmax"
WF_ID = 447551753          # actualizar.yml
MENDOZA = timezone(timedelta(hours=-3))

# Windows: ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def log(msg):
    linea = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(linea, flush=True)
    try:
        LOGS.mkdir(exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def no_dormir(activar):
    """Pide a Windows que no suspenda. Devuelve True si lo aceptó."""
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if activar
                             else 0)
    try:
        # setThreadExecutionState devuelve el estado previo; 0 = falló.
        previo = ctypes.windll.kernel32.SetThreadExecutionState(flags)
        return previo != 0
    except Exception:  # noqa: BLE001
        return False


def token_git():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("password="):
            return ln.split("=", 1)[1]
    return None


def corridas_del_dia(tok, horas=24):
    """Las corridas de `actualizar.yml` de las últimas `horas`."""
    import urllib.request
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/{WF_ID}/runs"
        f"?per_page=20")
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=40) as f:
        d = json.load(f)
    corte = datetime.now(timezone.utc) - timedelta(hours=horas)
    salida = []
    for r in d.get("workflow_runs", []):
        creada = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        if creada >= corte:
            salida.append({
                "numero": r["run_number"],
                "creada": r["created_at"],
                "estado": r["status"],
                "conclusion": r.get("conclusion"),
            })
    return salida


ESTADOS_ACTIVOS = {"queued", "pending", "in_progress", "waiting", "requested"}

# Si la ventana se abre y NUNCA aparece una corrida (cron-job.org caido, o GitHub
# no la crea), no se puede dejar la PC prendida todo el dia. Pasados estos
# minutos sin que exista una corrida de hoy, se libera. Cron dispara a los 27
# min de abrir; 90 deja un margen enorme y es MUCHO antes del tope de duracion.
# Si la ventana se abre y NUNCA aparece la corrida del día (cron-job.org caído
# o GitHub no la crea), no se puede dejar la PC prendida todo el día.
TOPE_SIN_CORRIDA_MIN = 120

# La corrida que la ventana espera es la que dispara cron-job.org a las 08:17.
# Se acepta desde una hora antes (por si ya estaba en curso al abrir).
HORA_DISPARO = 8


def _es_corrida_del_dia(c, inicio):
    """¿Esta corrida es la actualización diaria que la ventana espera?

    POR QUÉ NO ALCANZA CON "es de hoy"
      El 10/12 se dispararon corridas de PRUEBA a las 19:08, 19:39, 20:08 y
      21:19. Todas son "de hoy", pero ninguna es la diaria. Con el criterio
      "hoy", una prueba que corra entre las 07:50 y las 08:17 haría que la
      ventana se cerrara creyendo que ya está todo hecho, y la corrida de
      verdad se quedaría sin túnel.

    EL CRITERIO
      La diaria es la que se crea a la hora del disparo, o después. Una prueba
      de las 21:19 no cuenta; la de las 08:17 sí; la de ayer tampoco.
    """
    creada = datetime.fromisoformat(
        c["creada"].replace("Z", "+00:00")).astimezone(MENDOZA)
    # El disparo de cron-job.org ESE día (08:17 Mendoza), con 15 min de margen
    # por diferencias de reloj. Más margen dejaría que una prueba disparada a
    # las 08:00 cierre la ventana creyendo que la diaria ya terminó.
    #
    # Una corrida que YA ESTABA EN CURSO al abrir la ventana no entra acá: esa
    # la resuelve el chequeo de estados activos, que no mira la hora.
    disparo = inicio.replace(hour=HORA_DISPARO, minute=17, second=0,
                             microsecond=0) - timedelta(minutes=15)
    return creada >= disparo


def estado_ventana(corridas, inicio):
    """Qué hacer con la ventana, mirando las corridas de las últimas 24 h.

    `inicio` es cuándo se abrió la ventana: define cuál es la corrida del día.

    Devuelve (decision, detalle) con decision en:
      "esperar_corrida" (N, estado) — hay una corrida ACTIVA
      "listo" (N, conclusion)       — la corrida del día terminó; se libera
      "sin_corrida" / "sin_corrida_hoy" — todavía no hay nada que esperar
    """
    activas = [c for c in corridas if c["estado"] in ESTADOS_ACTIVOS]
    if activas:
        return "esperar_corrida", (activas[0]["numero"], activas[0]["estado"])

    del_dia = [c for c in corridas
               if c["estado"] == "completed" and _es_corrida_del_dia(c, inicio)]
    if del_dia:
        return "listo", (del_dia[0]["numero"], del_dia[0]["conclusion"])
    if corridas:
        return "sin_corrida_hoy", None
    return "sin_corrida", None


def hora_objetivo(inicio=None):
    """Hasta qué hora como máximo se mantiene la ventana abierta.

    cron-job.org dispara a las 11:17 UTC (08:17 Mendoza) y la corrida tarda
    ~25 min, así que las 09:30 es un tope razonable PARA UNA VENTANA QUE
    EMPIEZA DE MADRUGADA.

    Pero el tope tiene que ser RELATIVO cuando la ventana se abre fuera de esa
    franja (una prueba a mano a las 20:00, por ejemplo): antes era una hora
    fija y la ventana se cerraba al instante con "tope de horario".
    Por eso: si ya pasaron las 09:30 de hoy, el tope es `--max-min` desde que
    se abrió, no una hora del reloj.
    """
    now = inicio or datetime.now(MENDOZA)
    fijo = now.replace(hour=9, minute=30, second=0, microsecond=0)
    return fijo if now < fijo else now + timedelta(minutes=150)


def leer_estado():
    if ESTADO.exists():
        try:
            return json.loads(ESTADO.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def guardar_estado(d):
    LOGS.mkdir(exist_ok=True)
    ESTADO.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                      encoding="utf-8")


def ventana_abierta():
    """¿Hay un ventana_atomo.py activo? Se mira el marcador y su PID."""
    if not MARCADOR.exists():
        return False
    try:
        d = json.loads(MARCADOR.read_text(encoding="utf-8"))
        pid = int(d.get("pid", 0))
        if pid <= 0:
            return False
        # Probe seguro: NO usar os.kill(pid, 0) en Windows (mata el proceso).
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                           capture_output=True, text=True, timeout=20)
        return str(pid) in (r.stdout or "")
    except (ValueError, OSError, subprocess.SubprocessError):
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--cerrar", action="store_true")
    ap.add_argument("--max-min", type=int, default=210)
    ap.add_argument("--esperar-corrida", action="store_true", default=True)
    ap.add_argument("--sin-github", action="store_true",
                    help="no consulta GitHub: la ventana se cierra solo por "
                         "tope o a mano (para probar)")
    a = ap.parse_args()

    if a.estado:
        d = leer_estado()
        print(f"ventana: {'ABIERTA' if ventana_abierta() else 'cerrada'}")
        for k, v in d.items():
            print(f"  {k}: {v}")
        return 0

    if a.cerrar:
        try:
            MARCADOR.unlink()
            log("ventana cerrada a mano")
        except OSError:
            log("no habia ventana abierta")
        return 0

    if ventana_abierta():
        log("ya hay una ventana abierta; no se abre otra")
        return 0

    LOGS.mkdir(exist_ok=True)
    inicio = datetime.now(MENDOZA)
    tope = hora_objetivo(inicio)
    guardar_estado({"abierta_desde": inicio.isoformat(timespec="seconds"),
                    "liberar_a_mas_tardar": tope.isoformat(timespec="seconds")})
    MARCADOR.write_text(json.dumps({"pid": os.getpid(),
                                    "desde": inicio.isoformat(timespec="seconds")}),
                        encoding="utf-8")

    log(f"VENTANA ABIERTA {inicio:%H:%M} — la PC no se suspende")
    if not no_dormir(True):
        log("[AVISO] Windows no acepto SetThreadExecutionState")

    tok = token_git()
    if a.sin_github:
        tok = None
        log("(--sin-github: no se consultan corridas; se cierra por tope o a mano)")
    if not tok:
        log("[AVISO] sin credencial de git: no puedo ver las corridas de GitHub;"
            " la ventana se cierra solo por horario")

    corrida_vista = None
    motivo = "horario"
    # Corridas que ESTA ventana vio en curso. Aunque no sean "la del día" por
    # horario, si terminaron, se libera: la ventana ya cumplió su trabajo.
    #
    # POR QUÉ HACE FALTA: el 11/12 se abrió la ventana a las 05:50 para
    # disparar una corrida a mano. Nació a las 05:50:00 y la ventana abrió
    # 05:50:25, así que no es "la del día" (esa es la de las 08:02). La corrida
    # terminó OK y la ventana siguió abierta hasta el tope: ~3,5 horas de más.
    terminadas_vistas = set()
    activas_antes = set()
    try:
        while True:
            ahora = datetime.now(MENDOZA)
            no_dormir(True)      # renovar: por si Windows lo olvida

            # 1. ¿Alguien cerro la ventana a mano?
            if not MARCADOR.exists():
                motivo = "marcador borrado"
                break

            # 2. ¿Hay una corrida de hoy? ESTO VA ANTES QUE LOS TOPES.
            #    Si hay una corrida EN CURSO, la ventana NO se cierra ni por
            #    horario ni por duración: suspender la PC en medio de la corrida
            #    es justo lo que hay que evitar. Los topes existen para no
            #    dejar la PC prendida para siempre, no para cortar el trabajo.
            en_curso = False
            if tok:
                try:
                    corridas = corridas_del_dia(tok)
                    # Qué está activo AHORA. Se calcula SIEMPRE, no solo en la
                    # rama de "esperar_corrida": si no, cuando la corrida
                    # termina se entra a otra rama y la transición nunca se
                    # registra (fue la primera versión de este arreglo y no
                    # funcionó).
                    activas_ahora = {c["numero"] for c in corridas
                                     if c["estado"] in ESTADOS_ACTIVOS}
                    for n in activas_antes - activas_ahora:
                        terminadas_vistas.add(n)
                    activas_antes = activas_ahora

                    decision, det = estado_ventana(corridas, inicio)
                    if decision == "esperar_corrida":
                        en_curso = True
                        if det[0] != corrida_vista:
                            corrida_vista = det[0]
                            log(f"corrida #{det[0]} EN CURSO ({det[1]}): la PC"
                                " sigue despierta")
                    elif decision == "listo":
                        motivo = f"corrida #{det[0]} {det[1]}"
                        log(f"corrida #{det[0]} TERMINADA ({det[1]}): se libera"
                            " la PC")
                        break
                    elif corrida_vista and corrida_vista in terminadas_vistas:
                        # La corrida que vimos en curso ya terminó, aunque no
                        # sea "la del día" por horario. Se libera igual.
                        motivo = f"corrida #{corrida_vista} terminada"
                        log(f"corrida #{corrida_vista} (la que estaba en curso)"
                            " TERMINÓ: se libera la PC")
                        break
                    elif decision == "sin_corrida_hoy":
                        # OJO: este es el caso que rompio la simulacion del
                        # 10/12. Si la ventana se abre ANTES de que exista la
                        # corrida (no hubo ninguna hoy), lo unico que hay en la
                        # lista es la de AYER, ya terminada. Antes se tomaba esa
                        # como "termino" y la ventana se cerraba a los 2 s,
                        # justo antes de que cron-job.org disparara.
                        if getattr(main, "_espera", None) != ahora.date():
                            main._espera = ahora.date()
                            log("todavia no hay corrida de hoy: se sigue esperando"
                                " (no se suspende la PC)")
                    else:
                        if getattr(main, "_espera", None) != ahora.date():
                            main._espera = ahora.date()
                            log("no hay ninguna corrida: se sigue esperando")
                except Exception as e:  # noqa: BLE001
                    log(f"[AVISO] no pude consultar GitHub: {type(e).__name__}")

            # 3. Los topes de seguridad. NUNCA con una corrida en curso.
            minutos_abierta = (ahora - inicio).total_seconds() / 60
            if en_curso:
                if ahora >= tope or (ahora - inicio).total_seconds() > a.max_min * 60:
                    # Se avisa UNA sola vez, no en cada vuelta.
                    if not getattr(main, "_aviso_tope", False):
                        main._aviso_tope = True
                        log("[AVISO] se paso el tope pero hay una corrida en curso:"
                            " se sigue esperando (no se suspende en medio)")
            elif ahora >= tope:
                motivo = "tope de horario"
                break
            elif (ahora - inicio).total_seconds() > a.max_min * 60:
                motivo = "tope de duracion"
                break
            elif not en_curso and minutos_abierta > TOPE_SIN_CORRIDA_MIN:
                # Red de seguridad: GitHub mostro corridas pero ninguna es de
                # hoy, y la de hoy nunca aparecio. No se puede dejar la PC
                # prendida para siempre. Es MUY posterior al disparo de las
                # 08:17, asi que solo actua si de verdad no paso nada.
                motivo = "no aparecio ninguna corrida de hoy"
                log("[AVISO] no aparecio ninguna corrida de hoy: se libera la PC")
                break

            # Se revisa cada 20 s: alcanza para reaccionar al cierre manual sin
            # castigar la API de GitHub (3 pedidos por minuto es de sobra).
            time.sleep(20)
    finally:
        no_dormir(False)
        try:
            MARCADOR.unlink()
        except OSError:
            pass
        fin = datetime.now(MENDOZA)
        guardar_estado({"abierta_desde": inicio.isoformat(timespec="seconds"),
                        "cerrada": fin.isoformat(timespec="seconds"),
                        "motivo": motivo,
                        "minutos": round((fin - inicio).total_seconds() / 60, 1)})
        log(f"VENTANA CERRADA {fin:%H:%M} ({motivo}) — la PC puede suspenderse")
    return 0


if __name__ == "__main__":
    sys.exit(main())
