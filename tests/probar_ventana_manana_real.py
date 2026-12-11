"""Prueba en vivo con las horas REA LES, pero en la mañana.

El problema para probar esto hoy: ya son las 21:xx del 10/12, así que la
corrida diaria DE HOY (la de las 08:17) ya terminó y la ventana hace bien en
cerrarse.

Entonces se le miente a la función sobre la hora, pero no sobre los datos: se
usan las corridas REALES que devuelve la API y se le pregunta qué haría si
abriera mañana a las 07:50. Si contesta "cerrar", el ensayo de mañana falla.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
sys.path.insert(0, str(BASE / "tests"))

import ventana_atomo as v                      # noqa: E402
from simular_ciclo import token, corridas_reales  # noqa: E402

MENDOZA = timezone(timedelta(hours=-3))


def fila(n, utc, estado, concl=None):
    return {"numero": n, "creada": utc, "estado": estado, "conclusion": concl}


tok = token()
reales = corridas_reales(tok)
print(f"corridas reales que devuelve GitHub ahora mismo: {len(reales)}")
for c in reales[:8]:
    t = datetime.fromisoformat(c["creada"].replace("Z", "+00:00")).astimezone(MENDOZA)
    print(f"  #{c['numero']:<3} {t:%d/%m %H:%M} Mdz  {c['estado']:10s} {c['conclusion']}")

fallas = 0

# --- 1. La ventana de MAÑANA a las 07:50, con las corridas reales de hoy ---
print("\n=== si la ventana abriera MAÑANA a las 07:50 (07:50 del 11/12) ===")
manana = datetime(2026, 12, 11, 7, 50, tzinfo=MENDOZA)
# Se simula el listado tal como llegará: las de hoy + nada nuevo.
d, det = v.estado_ventana(reales, manana)
if d == "listo":
    print(f"  [FALLA] se cerraría por la corrida #{det[0]} ({det[1]})")
    print("  -> esa corrida es de HOY, no de mañana. El ensayo de mañana fallaría.")
    fallas += 1
else:
    print(f"  OK    no se cierra ({d}); esperaría la corrida de mañana")

# --- 2. Y si llega la corrida de mañana a las 08:17, ahí sí libera ---
print("\n=== cuando llega la corrida de MAÑANA a las 08:17 ===")
manana_disp = fila(99, "2026-12-11T11:17:00Z", "completed", "success")
d, det = v.estado_ventana([manana_disp] + reales, manana)
if d == "listo" and det[0] == 99:
    print(f"  OK    libera con la corrida #{det[0]}")
else:
    print(f"  [FALLA] {d} {det}")
    fallas += 1

# --- 3. Mientras corre, no la corta ---
print("\n=== mientras la de mañana corre ===")
manana_corriendo = fila(99, "2026-12-11T11:17:00Z", "in_progress")
d, det = v.estado_ventana([manana_corriendo] + reales, manana)
if d == "esperar_corrida":
    print(f"  OK    espera a la #{det[0]}")
else:
    print(f"  [FALLA] {d}")
    fallas += 1

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
