"""La ventana solo se cierra con LA CORRIDA DEL DÍA, no con cualquier corrida.

HISTORIA (10/12) — esto falló DOS veces.
  1. Primera versión: la ventana abría a las 07:50 y veía la corrida de AYER
     ya terminada -> cerraba a los 2 s. La PC se suspendía 27 min antes del
     disparo y el túnel moría.
  2. Segunda versión (criterio "es de hoy"): se dispararon corridas de PRUEBA
     a las 19:08, 19:39, 20:08 y 21:19. Todas son "de hoy" pero ninguna es la
     diaria. Una prueba que corra entre 07:50 y 08:17 haría que la ventana se
     cerrara creyendo que ya está todo hecho.

  Criterio final: la corrida del día es la que se crea a las 08:17 (el disparo
  de cron-job.org) o después. Se acepta desde la hora anterior.

  Este archivo usa las horas REALES de esas corridas.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

import ventana_atomo as v  # noqa: E402

MENDOZA = timezone(timedelta(hours=-3))
fallas = 0
oks = 0


def check(nombre, obtenido, esperado):
    global fallas, oks
    if obtenido == esperado:
        oks += 1
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}\n        esperado: {esperado!r}"
              f"\n        obtenido: {obtenido!r}")


def corrida(n, utc, estado="completed", conclusion="success"):
    return {"numero": n, "creada": utc, "estado": estado,
            "conclusion": conclusion if estado == "completed" else None}


# Las corridas reales del 10/12 (UTC), como las devuelve la API.
R11 = corrida(11, "2026-12-11T00:19:26Z")   # 10/12 21:19 Mendoza (PRUEBA)
R10 = corrida(10, "2026-12-11T00:11:21Z", "cancelled")  # 21:11 (cancelled)
R9 = corrida(9, "2026-12-11T00:11:00Z")     # 21:11 Mendoza (PRUEBA)
R8 = corrida(8, "2026-12-10T23:08:50Z")     # 20:08 Mendoza (PRUEBA)
DIARIA = corrida(5, "2026-12-10T11:17:00Z")  # 08:17 Mendoza (LA DIARIA)

print("=== EL CASO REAL: ventana de la mañana del 11/12 a las 07:50 ===")
manana = datetime(2026, 12, 11, 7, 50, tzinfo=MENDOZA)
# A las 07:50, la API devuelve las corridas de las últimas 24 h: todas las
# pruebas de ayer (21:19, 21:11, 20:08) + la diaria de ayer (08:17) + nada de hoy.
lista = [R11, R10, R9, R8, DIARIA]
d, det = v.estado_ventana(lista, manana)
check("con las pruebas de ayer, NO cierra", d, "sin_corrida_hoy")
check("  no devuelve numero", det, None)

print("\n=== una prueba que corre entre 07:50 y 08:17 NO cuenta ===")
prueba_temprana = corrida(20, "2026-12-11T11:00:00Z")  # 11/12 08:00 Mendoza
d, _ = v.estado_ventana([prueba_temprana] + lista, manana)
check("prueba 08:00 terminada -> sigue esperando", d, "sin_corrida_hoy")

print("\n=== la diaria de las 08:17 SÍ cuenta ===")
diaria_hoy = corrida(21, "2026-12-11T11:17:00Z")       # 11/12 08:17 Mendoza
d, det = v.estado_ventana([diaria_hoy] + lista, manana)
check("diaria 08:17 terminada -> listo", d, "listo")
check("  numero", det[0], 21)

print("\n=== y si la diaria falló, también libera ===")
diaria_mal = corrida(22, "2026-12-11T11:17:00Z", conclusion="failure")
d, det = v.estado_ventana([diaria_mal], manana)
check("diaria fallida -> listo igual", d, "listo")
check("  conclusion", det[1], "failure")

print("\n=== una corrida que YA estaba en curso al abrir SIEMPRE cuenta ===")
# Si la ventana abre y hay algo corriendo, se espera a eso sin importar la hora.
temprano = datetime(2026, 12, 11, 7, 0, tzinfo=MENDOZA)
siete_diecisiete = corrida(23, "2026-12-11T10:17:00Z", "in_progress")  # 07:17
d, det = v.estado_ventana([siete_diecisiete], temprano)
check("corrida en curso de las 07:17 -> espera", d, "esperar_corrida")
check("  y es esa", det[0], 23)
# Pero ya terminada a las 07:17 NO cierra la ventana del día.
siete_diecisiete_ok = corrida(24, "2026-12-11T10:17:00Z")            # 07:17
d, _ = v.estado_ventana([siete_diecisiete_ok], temprano)
check("terminada 07:17 con ventana abierta 07:00 -> NO cierra", d,
      "sin_corrida_hoy")

print("\n=== todos los estados ACTIVOS cuentan como en curso ===")
for estado in ("queued", "pending", "in_progress", "waiting", "requested"):
    d, det = v.estado_ventana([corrida(30, "2026-12-11T11:20:00Z", estado)]
                              + lista, manana)
    check(f"#{30} {estado} -> espera", d, "esperar_corrida")

print("\n=== activa gana sobre terminada ===")
d, det = v.estado_ventana([corrida(31, "2026-12-11T11:30:00Z", "in_progress"),
                           diaria_hoy], manana)
check("en curso + diaria terminada -> espera", d, "esperar_corrida")
check("  y es la en curso", det[0], 31)

print("\n=== lista vacía ===")
check("sin corridas -> sigue esperando", v.estado_ventana([], manana)[0],
      "sin_corrida")

print("\n=== los topes son coherentes ===")
check("TOPE_SIN_CORRIDA_MIN es int", isinstance(v.TOPE_SIN_CORRIDA_MIN, int), True)
check("  posterior al disparo (>27 min desde apertura)",
      v.TOPE_SIN_CORRIDA_MIN > 30, True)
check("  previa al tope de duración (210)", v.TOPE_SIN_CORRIDA_MIN < 210, True)
check("HORA_DISPARO = 8", v.HORA_DISPARO, 8)

print(f"\nRESULTADO: {oks} OK, {fallas} fallas")
sys.exit(1 if fallas else 0)
