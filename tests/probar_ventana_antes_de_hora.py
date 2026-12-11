"""La ventana se libera cuando termina la corrida que ella misma vio en curso.

EL BUG (corrida #12, 11/12 05:50)
  Se abrió la ventana a las 05:50 para disparar una corrida a mano (el ciclo
  simulado). La corrida nació a las **05:50:00** y la ventana abrió a las
  **05:50:25**: 25 segundos después.

  `_es_corrida_del_dia` cuenta desde las 08:02 (el disparo de cron-job.org), así
  que la #12 **nunca** fue "la del día". La ventana la vio "EN CURSO" y esperó
  bien, pero cuando terminó no tenía con qué darla por terminada: siguió
  despierta hasta el tope, ~3,5 horas de más.

  ESTO NO AFECTA A LA VENTANA DE LA MAÑANA, que abre 07:50 y espera la de
  08:17. Afecta al disparo a mano fuera de horario.

LA REGLA NUEVA
  Si la ventana vio una corrida EN CURSO y después esa corrida ya no está
  activa, terminó: se libera. Sin tocar el criterio de "la corrida del día",
  que sigue siendo el de las 08:02.

  Ojo con el orden: una prueba disparada a las 08:00 NO cierra la ventana de
  la mañana (la diaria todavía no vino). Ese caso lo sigue decidiendo
  `_es_corrida_del_dia`, y estas pruebas lo verifican.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import ventana_atomo as v  # noqa: E402

MENDOZA = timezone(timedelta(hours=-3))
fallas = 0


def check(nombre, obtenido, esperado):
    global fallas
    if obtenido == esperado:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}: esperado {esperado!r}, obtenido {obtenido!r}")


def check_cierra(nombre, motivo, debe_cerrar):
    """Para el resultado del bucle: `motivo` es texto o None."""
    global fallas
    cerro = motivo is not None
    if cerro == debe_cerrar:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}: {'cierra' if cerro else 'NO cierra'} "
              f"(motivo={motivo!r})")


def corrida(n, hh, mm, ss=0, estado="completed", concl="success", dia=11):
    t = datetime(2026, 12, dia, hh, mm, ss, tzinfo=MENDOZA)
    return {"numero": n, "estado": estado, "conclusion": concl,
            "creada": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


print("=== el caso real: la corrida NO es 'la del día' ===")
inicio = datetime(2026, 12, 11, 5, 50, 25, tzinfo=MENDOZA)
r12 = corrida(12, 5, 50, 0)          # nació 25 s ANTES de abrir la ventana
check("la #12 no cuenta como 'la del día'",
      v._es_corrida_del_dia(r12, inicio), False)
check("por eso estado_ventana NO devuelve listo",
      v.estado_ventana([r12], inicio)[0], "sin_corrida_hoy")


# --- Simula el bucle de la ventana con la lista de corridas que va cambiando ---
def bucle(inicio, pasos):
    """Reproduce la lógica del bucle sin esperar de verdad.

    `pasos` es una lista de listas de corridas: lo que devuelve GitHub en cada
    vuelta. Devuelve (motivo, log) o (None, log) si no se liberó.
    """
    corrida_vista = None
    terminadas_vistas = set()
    activas_antes = set()
    registro = []
    for corridas in pasos:
        activas_ahora = {c["numero"] for c in corridas if c["estado"] in v.ESTADOS_ACTIVOS}
        for n in activas_antes - activas_ahora:
            terminadas_vistas.add(n)
        activas_antes = activas_ahora
        decision, det = v.estado_ventana(corridas, inicio)
        if decision == "esperar_corrida":
            if det[0] != corrida_vista:
                corrida_vista = det[0]
                registro.append(f"#{det[0]} EN CURSO")
        elif decision == "listo":
            return f"corrida #{det[0]} {det[1]}", registro
        elif corrida_vista and corrida_vista in terminadas_vistas:
            return f"corrida #{corrida_vista} terminada", registro
    return None, registro


print("\n=== el bucle real: la #12 pasa de activa a terminada ===")
en_curso = corrida(12, 5, 50, 0, estado="in_progress", concl=None)
motivo, reg = bucle(inicio, [[en_curso], [en_curso], [r12]])
check_cierra("se libera", motivo, True)
check_cierra("dice que fue la #12", "#12" in (motivo or ""), True)
check_cierra("la vio en curso antes", any("#12 EN CURSO" in r for r in reg), True)

print("\n=== si la corrida sigue activa, NO se libera ===")
motivo, _ = bucle(inicio, [[en_curso], [en_curso], [en_curso]])
check_cierra("sigue esperando", motivo, False)

print("\n=== sin haberla visto en curso, no se libera sola ===")
motivo, _ = bucle(inicio, [[r12], [r12]])
check_cierra("no se inventa un cierre", motivo, False)

print("\n=== LA VENTANA DE LA MAÑANA NO CAMBIÓ ===")
manana = datetime(2026, 12, 11, 7, 50, tzinfo=MENDOZA)
prueba_0800 = corrida(20, 8, 0)
check("una prueba de las 08:00 no es 'la del día'",
      v._es_corrida_del_dia(prueba_0800, manana), False)
diaria = corrida(21, 8, 17)
check("la diaria de las 08:17 sí", v._es_corrida_del_dia(diaria, manana), True)
check("y cierra la ventana", v.estado_ventana([diaria], manana)[0], "listo")
de_ayer = corrida(11, 21, 19, dia=10)
check("la de ayer no", v.estado_ventana([de_ayer], manana)[0], "sin_corrida_hoy")

print("\n=== una prueba de las 08:00 vista en curso: al terminar, cierra ===")
# Es correcto: la ventana ya cumplió, aunque la diaria de las 08:17 venga
# después y no haya tunel. Eso NO es peor que quedarse prendida 3 horas.
p20_act = corrida(20, 8, 0, estado="in_progress", concl=None)
motivo, _ = bucle(manana, [[p20_act], [prueba_0800]])
check_cierra("cierra cuando termina", motivo, True)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
