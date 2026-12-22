"""¿La ventana se cierra cuando corresponde? Prueba de la lógica de decisión.

No se prueba esperando de verdad (tardaría 25 min). Se prueba la condicion que
decide: "¿ya hay una corrida de hoy terminada y ninguna en curso?".
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX")
sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX\scripts")

MENDOZA = timezone(timedelta(hours=-3))
OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def decidir(corridas, ahora):
    """La MISMA lógica de ventana_atomo.py, aislada para poder probarla.

    Devuelve: 'seguir' | 'cerrar'. No cierra si:
      - hay una corrida en curso, o
      - la última terminada es de otro día.
    """
    en_curso = [c for c in corridas if c["estado"] != "completed"]
    if en_curso:
        return "seguir"
    terminadas = [c for c in corridas if c["estado"] == "completed"]
    if not terminadas:
        return "seguir"
    creada = datetime.fromisoformat(
        terminadas[0]["creada"].replace("Z", "+00:00")).astimezone(MENDOZA)
    return "cerrar" if creada.date() == ahora.date() else "seguir"


ahora = datetime.now(MENDOZA)
hoy = ahora.strftime("%Y-%m-%d")
ayer = (ahora - timedelta(days=1)).strftime("%Y-%m-%d")


def c(num, estado, dia, concl=None):
    return {"numero": num, "estado": estado, "conclusion": concl,
            "creada": f"{dia}T11:17:00Z"}


print("=== la ventana NO debe cerrarse antes de tiempo ===")
chequear("sin corridas -> sigue",
         decidir([], ahora) == "seguir")
chequear("corrida en curso -> sigue",
         decidir([c(8, "in_progress", hoy)], ahora) == "seguir")
chequear("corrida en cola -> sigue",
         decidir([c(8, "queued", hoy)], ahora) == "seguir")
chequear("solo la de ayer terminada -> sigue",
         decidir([c(7, "completed", ayer, "success")], ahora) == "seguir")
chequear("una en curso + otra terminada -> sigue (la de hoy manda)",
         decidir([c(8, "in_progress", hoy), c(7, "completed", ayer, "success")],
                 ahora) == "seguir")

print("\n=== la ventana SÍ debe cerrarse cuando terminó ===")
chequear("corrida de hoy terminada OK -> cierra",
         decidir([c(8, "completed", hoy, "success")], ahora) == "cerrar")
chequear("corrida de hoy FALLIDA también cierra",
         decidir([c(8, "completed", hoy, "failure")], ahora) == "cerrar")

print("\n=== los topes NO pueden cortar una corrida en curso ===")


def decidir_con_tope(corridas, ahora, tope_vencido, duracion_vencida):
    """Espejo del bucle real: el tope solo corta si NO hay corrida en curso.

    Este es el bug que apareció en la prueba real del 10/12: con `--max-min 2`
    la ventana se cerró a los 2 minutos CON la corrida todavía en curso.
    """
    en_curso = [c for c in corridas if c["estado"] != "completed"]
    if en_curso:
        return "seguir"          # pase lo que pase con los topes
    if tope_vencido or duracion_vencida:
        return "cerrar-por-tope"
    terminadas = [c for c in corridas if c["estado"] == "completed"]
    if not terminadas:
        return "seguir"
    creada = datetime.fromisoformat(
        terminadas[0]["creada"].replace("Z", "+00:00")).astimezone(MENDOZA)
    return "cerrar" if creada.date() == ahora.date() else "seguir"


chequear("tope de duracion vencido + corrida EN CURSO -> sigue",
         decidir_con_tope([c(8, "in_progress", hoy)], ahora, False, True) == "seguir")
chequear("tope de horario vencido + corrida EN CURSO -> sigue",
         decidir_con_tope([c(8, "in_progress", hoy)], ahora, True, False) == "seguir")
chequear("tope de duracion vencido sin corrida -> cierra",
         decidir_con_tope([], ahora, False, True) == "cerrar-por-tope")
chequear("tope sin corrida y sin terminadas -> cierra",
         decidir_con_tope([c(7, "completed", ayer, "success")], ahora,
                          False, True) == "cerrar-por-tope")

print("\n=== el marcador y el PID ===")
import ventana_atomo as va  # noqa: E402

chequear("sin marcador -> ventana cerrada", not va.ventana_abierta())
va.MARCADOR.write_text('{"pid": 999999, "desde": "2026-12-10T08:00:00"}',
                       encoding="utf-8")
chequear("con un PID inexistente -> cerrada (no se queda colgada)",
         not va.ventana_abierta())
va.MARCADOR.write_text('{"pid": %d, "desde": "ahora"}' % __import__("os").getpid(),
                       encoding="utf-8")
chequear("con un PID vivo -> abierta", va.ventana_abierta())
va.MARCADOR.unlink()

print("\n=== no usar os.kill en Windows ===")
import io
src = io.open(r"D:\Escritorio\Workstation\MARKETMAX\scripts\ventana_atomo.py",
              encoding="utf-8").read()
# Se miran las lineas de CODIGO, no los comentarios: el propio archivo menciona
# os.kill en un comentario explicando justamente por que no se usa.
codigo = "\n".join(l for l in src.splitlines()
                   if not l.lstrip().startswith("#"))
chequear("usa tasklist, no os.kill",
         "os.kill" not in codigo and "tasklist" in codigo)

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
