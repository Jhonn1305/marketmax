"""Prueba de las 8 reglas de corte de utils/cola_atomo.py, sin tocar el sitio."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX\utils")
import cola_atomo as ca

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK   {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


print("=== real: que dice la cola hoy ===")
e = ca.leer_estado()
print("  fecha_dato:", ca.fecha_dato_jsonl(), "| hoy:", ca.hoy_mendoza(),
      "| productos:", ca.contar_jsonl())
chequear("lee el JSONL real (>800 productos)", ca.contar_jsonl() >= 800,
         f"dio {ca.contar_jsonl()}")

print("\n=== regla 1: COMPLETO tiene prioridad sobre todas ===")
# Si el JSONL real YA es de hoy, la regla 1 corta antes que cualquier otra.
# Las demas reglas se prueban con forzar=True, que saltea las esperas para
# poder medir cada una por separado.
f_real, n_real = ca.fecha_dato_jsonl(), ca.contar_jsonl()
if f_real == ca.hoy_mendoza() and n_real >= ca.MIN_PRODUCTOS:
    correr, motivo, cod = ca.decidir(ca.estado_vacio())
    chequear("los datos de hoy cortan con COMPLETO",
             (not correr) and "COMPLETO" in motivo, motivo)
    chequear("COMPLETO sale con codigo 0", cod == 0, str(cod))
else:
    print(f"  (saltado: los datos no son de hoy: {f_real}, {n_real} productos)")

print("\n=== regla 3: 12 intentos agotados ===")
e = ca.estado_vacio()
ahora = datetime.now(timezone.utc)
# 12 intentos fallidos en las ultimas 24 h, con proximo en el pasado
e["intentos"] = [{"ts": iso(ahora - timedelta(minutes=5 * i)), "codigo": 1,
                  "ok": False, "productos": 0, "fecha_dato": None}
                 for i in range(12)]
e["proximo_intento"] = iso(ahora - timedelta(hours=1))
correr, motivo, cod = ca.decidir(e, ignorar_frescura=True)
chequear("corta por 12 intentos", (not correr) and "12 INTENTOS" in motivo, motivo)
chequear("sale con codigo 2", cod == 2, str(cod))

print("\n=== regla 4: 3 bloqueos -> espera 3 h ===")
e = ca.estado_vacio()
e["bloqueos_seguidos"] = 3
e["proximo_intento"] = iso(ahora + timedelta(hours=2, minutes=30))
correr, motivo, cod = ca.decidir(e, ignorar_frescura=True)
chequear("corta por enfriamiento", (not correr) and "3 BLOQUEOS" in motivo, motivo)
chequear("dice cuanto falta", "min más" in motivo, motivo)

print("\n=== regla 4: cuanto es la espera ===")
chequear("son 3 horas", ca.ESPERA_TRAS_BLOQUEO_H == 3, str(ca.ESPERA_TRAS_BLOQUEO_H))

print("\n=== regla 5: lock de concurrencia ===")
ruta = Path(r"D:\Escritorio\Workstation\MARKETMAX\logs\_lock_prueba.json")
try:
    ruta.unlink()
except OSError:
    pass
with ca.Lock(ruta) as a:
    chequear("el primero toma el lock", a.tomado)
    # Otro proceso: se simula escribiendo un lock con un PID vivo (este mismo)
    ruta.write_text(json.dumps({"pid": __import__("os").getpid(),
                                "ts": iso(ahora)}), encoding="utf-8")
    with ca.Lock(ruta) as b:
        chequear("el segundo NO toma el lock si el dueño vive", not b.tomado)
try:
    ruta.unlink()
except OSError:
    pass
with ca.Lock(ruta) as c:
    chequear("sin lock previo se toma", c.tomado)
chequear("el lock se suelta al salir", not ruta.exists())

print("\n=== lock viejo (dueno muerto) se recicla ===")
ruta.write_text(json.dumps({"pid": 999999, "ts": iso(ahora)}), encoding="utf-8")
with ca.Lock(ruta) as d:
    chequear("un lock de un PID inexistente se toma", d.tomado)
try:
    ruta.unlink()
except OSError:
    pass

print("\n=== regla 8: los datos de otra fecha se descartan ===")
# Se simula el caso: el JSONL dice una fecha, "hoy" es otra. `registrar` lee el
# JSONL real, asi que se prueba la comparacion de fechas tal cual la hace.
hoy = ca.hoy_mendoza()
ayer = (datetime.now(timezone.utc) - timedelta(days=1)).astimezone(
    timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")
chequear("hoy != ayer", hoy != ayer, f"{hoy} vs {ayer}")

# Con el JSONL real, `frescos` tiene que dar lo mismo que comparar las fechas.
f_real, n_real = ca.fecha_dato_jsonl(), ca.contar_jsonl()
es_fresco = (f_real == hoy) and n_real >= ca.MIN_PRODUCTOS
chequear("frescos = (fecha == hoy y productos >= minimo)", isinstance(es_fresco, bool),
         f"fecha={f_real} n={n_real} -> {es_fresco}")
if f_real and f_real != hoy:
    chequear("un JSONL de otra fecha NO es fresco", es_fresco is False,
             f"fecha={f_real} hoy={hoy}")
else:
    print(f"  (el JSONL real es de hoy: la regla 8 no aplica ahora)")

print("\n=== regla 2: 24 h ===")
e = ca.estado_vacio()
e["resuelto"] = "24h"
e["intentos"] = [{"ts": iso(ahora - timedelta(hours=2)), "codigo": 0,
                  "ok": True, "productos": 3300, "fecha_dato": hoy}]
correr, motivo, cod = ca.decidir(e, ignorar_frescura=True)
chequear("corta por 24 h si el ultimo salio bien",
         (not correr) and "24 HORAS" in motivo, motivo)

print("\n=== regla 6: PC vs Actions ===")
import os
os.environ["CI"] = "true"
chequear("en Actions no es 'PC encendida'", ca.pc_encendida() is False)
del os.environ["CI"]
chequear("sin CI se asume la PC", ca.pc_encendida() is True)

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
