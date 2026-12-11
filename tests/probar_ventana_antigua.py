"""La ventana NO se puede cerrar con la corrida de ayer.

EL BUG QUE ESTO FIJA (simulacion del 10/12, corrida #9)
  A las 07:50 la ventana abre y consulta GitHub. Ese dia todavia no hay ninguna
  corrida, asi que la lista trae solo la de AYER, ya `completed`. El codigo la
  tomaba como "termino" y cerraba la ventana a los 2 segundos -- 27 minutos
  ANTES de que cron-job.org disparara. Si la PC se suspende ahi, el tunel se
  muere y Atomo vuelve a fallar por bloqueo de IP.

  Se vio en vivo: `ventana CERRADA` a las 21:10:58 con la corrida #9 `queued`.

LA REGLA QUE SE PRUEBA
  Solo una corrida ACTIVA (queued/pending/in_progress) o una corrida TERMINADA
  DE HOY cierran la ventana. Una de ayer, no.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

import ventana_atomo as v  # noqa: E402

MENDOZA = timezone(timedelta(hours=-3))
HOY = datetime(2026, 12, 11, 7, 50, tzinfo=MENDOZA)

fallas = 0
oks = 0


def check(nombre, obtenido, esperado):
    global fallas, oks
    if obtenido == esperado:
        oks += 1
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}\n        esperado: {esperado!r}\n        obtenido: {obtenido!r}")


def corrida(n, horas_atras, estado, conclusion=None):
    """Una corrida creada `horas_atras` horas antes de HOY (07:50 Mendoza)."""
    t = HOY - timedelta(hours=horas_atras)
    return {"numero": n, "creada": t.astimezone(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"),
            "estado": estado, "conclusion": conclusion}


print("=== el caso que fallo: solo la corrida de AYER ===")
ayer = [corrida(8, 9, "completed", "success")]        # ayer 22:50
d, det = v.estado_ventana(ayer, HOY)
check("una corrida de ayer NO cierra la ventana", d, "sin_corrida_hoy")
check("no devuelve datos de 'listo'", det, None)

print("\n=== lista vacia (GitHub sin corridas) ===")
d, _ = v.estado_ventana([], HOY)
check("sin corridas no cierra", d, "sin_corrida")

print("\n=== todos los estados ACTIVOS cuentan como en curso ===")
for estado in ("queued", "pending", "in_progress", "waiting", "requested"):
    d, det = v.estado_ventana([corrida(9, 0.1, estado)] + ayer, HOY)
    check(f"#{9} {estado} -> espera", d, "esperar_corrida")
    check(f"  y dice cual es", det[0], 9)

print("\n=== una corrida de HOY terminada si cierra ===")
d, det = v.estado_ventana([corrida(10, 2, "completed", "success")] + ayer, HOY)
check("terminada de hoy -> listo", d, "listo")
check("  numero", det[0], 10)
check("  conclusion", det[1], "success")

print("\n=== terminada de hoy con FALLA tambien libera (no se queda colgada) ===")
d, det = v.estado_ventana([corrida(10, 2, "completed", "failure")], HOY)
check("fallida de hoy -> listo igual", d, "listo")
check("  conclusion", det[1], "failure")

print("\n=== activa GANA sobre una terminada de hoy ===")
d, det = v.estado_ventana([corrida(11, 0.2, "in_progress"),
                           corrida(10, 2, "completed", "success")], HOY)
check("con una en curso, sigue esperando", d, "esperar_corrida")
check("  y es la en curso", det[0], 11)

print("\n=== bordes de fecha ===")
# A las 00:30 la ventana normal ya no corre, pero la funcion no debe romperse.
# La corrida de referencia es del 10/12 a las 22:00, que es AYER para las 00:30.
madrugada = datetime(2026, 12, 11, 0, 30, tzinfo=MENDOZA)
tarde_antier = [{"numero": 20,
                 "creada": "2026-12-11T01:00:00Z",   # 10/12 22:00 Mendoza
                 "estado": "completed", "conclusion": "success"}]
d, _ = v.estado_ventana(tarde_antier, madrugada)
check("00:30 con solo la corrida de las 22:00 de ayer -> sigue esperando",
      d, "sin_corrida_hoy")

# Medianoche exacta: la corrida de las 23:50 de ayer no es "de hoy".
justo = datetime(2026, 12, 11, 0, 0, tzinfo=MENDOZA)
d, _ = v.estado_ventana([{"numero": 21,
                          "creada": "2026-12-11T02:50:00Z",  # 10/12 23:50
                          "estado": "completed", "conclusion": "success"}], justo)
check("00:00 no cuenta la corrida de las 23:50 de ayer", d, "sin_corrida_hoy")

# Y la de las 00:10 de hoy SI cuenta.
d, _ = v.estado_ventana([{"numero": 22,
                          "creada": "2026-12-11T03:10:00Z",  # 11/12 00:10
                          "estado": "completed", "conclusion": "success"}], justo)
check("00:00 si ya hay una terminada de hoy -> listo", d, "listo")

print("\n=== tope de seguridad: existe y NO choca con los tope normales ===")
check("TOPE_SIN_CORRIDA_MIN definido", isinstance(v.TOPE_SIN_CORRIDA_MIN, int), True)
check("  es posterior al disparo (27 min desde la apertura)",
      v.TOPE_SIN_CORRIDA_MIN > 30, True)
check("  es previo al tope de duracion por defecto",
      v.TOPE_SIN_CORRIDA_MIN < 210, True)

print(f"\nRESULTADO: {oks} OK, {fallas} fallas")
sys.exit(1 if fallas else 0)
