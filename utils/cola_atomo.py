"""cola_atomo.py — reintentos horarios de Átomo, con cola y reglas de corte.

POR QUE EXISTE
Átomo es el único de los 5 súpers que falla por algo que no se arregla
reintentando rápido: el sitio NOS BLOQUEA LA IP (corta el puerto 443 por 3 a 19
minutos). Medido el 2/12: con 8 hilos el bloqueo duró 19 minutos; con 4 hilos no
pasó nunca. Si la IP está bloqueada, insistir en la misma corrida alarga el
bloqueo en vez de resolverlo.

Por eso el catálogo de Átomo es el que más veces queda viejo. Esta cola lo
reintenta CADA HORA, fuera de la cadena, hasta que una corrida trae datos del
día. Es independiente: si Átomo falla, los otros 4 súpers actualizan igual.

LAS 8 REGLAS DE CORTE
Un intento termina y NO se vuelve a intentar cuando se cumple cualquiera:

  1. COMPLETO      La corrida trajo datos con la fecha de hoy.
  2. 24 HORAS      Se hizo el intento y la corrida salió bien: se da por hecho,
                   aunque la fecha de los datos no sea exactamente hoy.
  3. 12 INTENTOS   Se agotaron los 12 intentos horarios del día.
  4. 3 BLOQUEOS    Tres bloqueos de IP seguidos -> se espera 3 HORAS antes del
                   próximo intento (no 1 hora): el bloqueo tarda en soltar.
  5. CONCURRENCIA  Otro intento de Átomo está en curso (lock). Se descarta este.
  6. PC ENCENDIDA  Si la PC está encendida, primero el proxy (ver regla 7).
  7. PROXY OK      Corrió por el proxy y trajo datos -> se da por bueno.
  8. FECHA AJENA   Los datos NO son de hoy -> se descartan y NO se cargan.

El archivo de estado (`logs/cola_atomo.json`) es la memoria de la cola: sin él,
"3 bloqueos seguidos" y "12 intentos" no se pueden contar.

USO
    python utils\\cola_atomo.py --correr-ahora   # intenta YA, aplica las reglas
    python utils\\cola_atomo.py --estado          # muestra la cola sin correr
    python utils\\cola_atomo.py --reporte         # solo imprime el estado en JSON
    python utils\\cola_atomo.py --reiniciar       # borra el estado (pruebas)

Sale con:
    0  hay datos frescos de hoy (o se cumplió una regla de "ya está")
    1  no hay datos frescos todavía; la cola sigue
    2  se cortó por bloqueo o por regla de espera
"""
import argparse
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
SCRAPER = BASE / "ATOMO" / "Atomo.py"
SALIDA = BASE / "ATOMO" / "atomo_catalogo_v1.jsonl"
PARCIAL = BASE / "ATOMO" / "atomo_parcial.jsonl"
ESTADO_SCRAPER = BASE / "ATOMO" / "atomo_estado.json"
ESTADO = BASE / "logs" / "cola_atomo.json"
LOGS = BASE / "logs"

PY = sys.executable

# ---- los limites de las 8 reglas ----
MAX_INTENTOS_DIA = 12          # regla 3
MAX_BLOQUEOS_SEGUIDOS = 3      # regla 4
ESPERA_TRAS_BLOQUEO_H = 3      # regla 4: 3 horas, no 1
MIN_PRODUCTOS = 800            # lo mismo que db/load.py (MIN_LINES_ATOMO)

# Códigos de salida de Atomo.py que significan "nos bloquearon".
#   2 = abortado por 3 fallos seguidos de conexion
BLOQUEO = 2
# Códigos que NO son bloqueo: 3 = pocos productos, 4 = guardia de precios,
# 5 = la muestra no coincide. Esos son bugs, no IP: reintentar sirve.
FALLA_NEGOCIO = (3, 4, 5)


# ---------------------------------------------------------------- estado

def ahora_utc():
    return datetime.now(timezone.utc)


def estado_vacio():
    return {
        "intentos": [],          # lista de {ts, codigo, ok, productos, fecha_dato}
        "bloqueos_seguidos": 0,
        "proximo_intento": None,  # ISO UTC; si es futuro, no se reintenta antes
        "resuelto": None,        # "completo" | "24h" | "12intentos" | ...
        "actualizado": None,
    }


def leer_estado():
    """Lee el estado de la cola. Si no existe o está roto, devuelve el vacío."""
    if not ESTADO.exists():
        return estado_vacio()
    try:
        d = json.loads(ESTADO.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return estado_vacio()
    base = estado_vacio()
    base.update(d if isinstance(d, dict) else {})
    return base


def guardar_estado(e):
    e["actualizado"] = ahora_utc().isoformat(timespec="seconds")
    ESTADO.parent.mkdir(exist_ok=True)
    try:
        ESTADO.write_text(json.dumps(e, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    except OSError as ex:
        print(f"[AVISO] no se pudo guardar {ESTADO.name}: {ex}")


# ---------------------------------------------------------------- helpers

def fecha_dato_jsonl():
    """Fecha (YYYY-MM-DD) de los datos que hay HOY en el JSONL, o None.

    Se lee `scraped_at` (lo escribe Atomo.py al final del barrido) y no la fecha
    del archivo: el commit de Actions y la copia local desfasan la hora del
    sistema, pero `scraped_at` viaja DENTRO del archivo.
    """
    if not SALIDA.exists():
        return None
    try:
        with open(SALIDA, "r", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                d = json.loads(ln)
                ts = d.get("scraped_at")
                if ts:
                    # Viene en UTC ISO; se pasa a fecha de Mendoza (UTC-3).
                    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    return (dt.astimezone(timezone(timedelta(hours=-3)))
                            ).strftime("%Y-%m-%d")
                break
    except (ValueError, OSError):
        return None
    return None


def hoy_mendoza():
    """Fecha de hoy en Mendoza. La base guarda `date('now')` UTC, pero el usuario
    decide "¿es de hoy?" mirando su propio calendario."""
    return ahora_utc().astimezone(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")


def contar_jsonl():
    if not SALIDA.exists():
        return 0
    n = 0
    try:
        with open(SALIDA, "r", encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    n += 1
    except OSError:
        return 0
    return n


def proceso_vivo(pid):
    """¿Existe un proceso con ese PID? Sirve para saber si un lock quedó colgado.

    OJO: acá NO se usa `os.kill(pid, 0)`. En Unix eso "prueba" el proceso, pero
    en WINDOWS `os.kill` NO tiene señal 0 y TerminateProcess es lo primero que
    hace: con la firma de la señal 0 mata el proceso de verdad. Se probó y
    cerró el propio proceso de la prueba. Por eso:
        - en Windows, `tasklist`
        - en Unix, `os.kill` con la señal 0 (ahí sí es solo una prueba)
    """
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            r = subprocess.run(
                ["tasklist", "/FI", f"PID eq {int(pid)}", "/NH"],
                capture_output=True, text=True, timeout=15,
                encoding="utf-8", errors="replace")
            salida = (r.stdout or "").strip()
            # Sin procesos, tasklist imprime "INFO: No tasks..." (o en inglés).
            return str(int(pid)) in salida
        os.kill(pid, 0)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def pc_encendida():
    """¿Esta corrida es en la PC (regla 6) o en Actions?

    Regla 6: si la PC está encendida, el intento que puede usar el proxy es el
    de la PC. En Actions no hay proxy: no sirve pedirlo desde ahí.
    En Actions `CI` está seteado; sin `CI` se asume la PC.
    """
    return not os.environ.get("CI")


def proxy_disponible():
    """Hay un proxy configurado para el intento (regla 7)."""
    if os.environ.get("MRK_PROXY"):
        return os.environ["MRK_PROXY"]
    p = BASE / "proxy.txt"
    if p.exists():
        v = p.read_text(encoding="utf-8", errors="replace").strip()
        return v or None
    return None


def intentos_hoy(e):
    """Intentos hechos en las últimas 24 h (la cola es diaria, no de calendario)."""
    corte = ahora_utc() - timedelta(hours=24)
    n = 0
    for i in e.get("intentos", []):
        try:
            if datetime.fromisoformat(i["ts"].replace("Z", "+00:00")) >= corte:
                n += 1
        except (KeyError, ValueError):
            continue
    return n


def proximo_permitido(e):
    """Cuando se puede volver a intentar, o None si no hay freno."""
    p = e.get("proximo_intento")
    if not p:
        return None
    try:
        return datetime.fromisoformat(p.replace("Z", "+00:00"))
    except ValueError:
        return None


# ---------------------------------------------------------------- reglas

def decidir(e, forzar=False, ignorar_frescura=False):
    """Aplica las 8 reglas ANTES de correr. Devuelve (correr, motivo, codigo).

    `codigo` es el de salida que corresponde si NO se corre.

    Dos escape hatchs, distintos:
      - `ignorar_frescura=True`: saltea SOLO la regla 1. Sirve cuando se quiere
        ver si las otras reglas cortarían (es lo que usan las pruebas: si no,
        COMPLETO gana siempre y no se puede medir la 2, la 3 ni la 4).
      - `forzar=True`: saltea TODAS las esperas (2, 3, 4). Es para correr a mano.
    """
    hoy = hoy_mendoza()

    # Regla 1: ya hay datos de hoy.
    f = fecha_dato_jsonl()
    if (f == hoy and contar_jsonl() >= MIN_PRODUCTOS
            and not forzar and not ignorar_frescura):
        return False, f"COMPLETO: los datos ya son de hoy ({f})", 0

    # Regla 2: ya se intentó y salió bien hace menos de 24 h.
    if e.get("resuelto") in ("completo", "24h") and not forzar:
        ultimo = e["intentos"][-1] if e.get("intentos") else None
        if ultimo and ultimo.get("ok"):
            return False, f"24 HORAS: ya se intentó hoy ({ultimo['ts']})", 0

    # Regla 3: se agotaron los 12 intentos.
    hechos = intentos_hoy(e)
    if hechos >= MAX_INTENTOS_DIA and not forzar:
        return False, (f"12 INTENTOS: ya se intentó {hechos} veces en 24 h"), 2

    # Regla 4: enfriamiento por bloqueos (3 h, no 1).
    prox = proximo_permitido(e)
    if prox and prox > ahora_utc() and not forzar:
        falta = (prox - ahora_utc()).total_seconds() / 60
        return False, (f"3 BLOQUEOS: esperando {falta:.0f} min más "
                       f"(hasta {prox:%H:%M} UTC)"), 2

    # Regla 5: concurrencia. Un lock por archivo; si otro proceso lo tiene, no.
    # (El lock real se toma en `correr_intento`; acá solo se informa.)

    # Regla 6/7: PC encendida -> primero el proxy.
    # OJO (seccion 78): ANTES solo se usaba el proxy si `pc_encendida()` (o sea
    # correr en la PC, no en Actions). En Actions el tunel de casa TAMBIEN se
    # puede usar: el workflow `atomo_cola.yml` ahora le pasa
    # `ATOMO_PROXY_URL`/`ATOMO_PROXY_TOKEN` (los mismos secretos que
    # `actualizar.yml`). `Atomo.py` los lee solo (`hay_tunel()`), asi que aca
    # solo hay que NO descartar el intento: si hay tunel configurado (por env
    # `ATOMO_PROXY_URL` o por `MRK_PROXY`/`proxy.txt`), se intenta con el.
    p = proxy_disponible()
    if (os.environ.get("ATOMO_WORKER_URL", "").strip()
            and os.environ.get("ATOMO_WORKER_TOKEN", "").strip()):
        return True, "PROXY: se usa el Worker de Cloudflare (ATOMO_WORKER_URL)", 0
    if os.environ.get("ATOMO_PROXY_URL", "").strip():
        return True, "PROXY: se usa el tunel de casa (ATOMO_PROXY_URL)", 0
    if pc_encendida():
        if p:
            return True, f"PROXY: la PC está encendida, se usa {p}", 0
        return True, "PC ENCENDIDA: sin proxy configurado, intento local", 0
    return True, "intento directo", 0


class Lock:
    """Regla 5: un solo intento de Átomo a la vez.

    Se usa un archivo de lock con PID y hora. Si el proceso dueño ya no existe
    (o el lock tiene más de 2 h), se considera abandonado y se toma.
    """

    VIEJO_S = 2 * 3600

    def __init__(self, ruta):
        self.ruta = ruta
        self.tomado = False

    def __enter__(self):
        self.ruta.parent.mkdir(exist_ok=True)
        if self.ruta.exists():
            try:
                d = json.loads(self.ruta.read_text(encoding="utf-8"))
                ts = datetime.fromisoformat(d["ts"].replace("Z", "+00:00"))
                edad = (ahora_utc() - ts).total_seconds()
                pid = int(d.get("pid", 0))
                if edad < self.VIEJO_S and pid and proceso_vivo(pid):
                    self.dueno = d
                    return self
            except (ValueError, OSError, KeyError, TypeError):
                pass
            try:
                self.ruta.unlink()
            except OSError:
                pass
        try:
            self.ruta.write_text(json.dumps(
                {"pid": os.getpid(), "ts": ahora_utc().isoformat(timespec="seconds")}),
                encoding="utf-8")
            self.tomado = True
        except OSError:
            pass
        return self

    def __exit__(self, *a):
        if self.tomado:
            try:
                self.ruta.unlink()
            except OSError:
                pass
        return False


def correr_intento(timeout=1800):
    """Corre Atomo.py una vez. Devuelve (codigo, salida_de_texto, segundos)."""
    t0 = time.time()
    try:
        r = subprocess.run(
            [PY, "-u", str(SCRAPER)],
            cwd=str(BASE), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        return r.returncode, (r.stdout or "") + (r.stderr or ""), time.time() - t0
    except subprocess.TimeoutExpired:
        return "timeout", f"superó {timeout}s", time.time() - t0
    except OSError as ex:
        return "error", f"{type(ex).__name__}: {ex}", time.time() - t0


def registrar(e, codigo, segundos, salida):
    """Anota el intento en el estado y aplica las reglas de corte."""
    hoy = hoy_mendoza()
    productos = contar_jsonl()
    f = fecha_dato_jsonl()

    # Regla 8: los datos NO son de hoy -> se descartan (no se cargan).
    frescos = (f == hoy) and productos >= MIN_PRODUCTOS

    intento = {
        "ts": ahora_utc().isoformat(timespec="seconds"),
        "codigo": codigo,
        "segundos": round(segundos, 1),
        "productos": productos,
        "fecha_dato": f,
        "ok": codigo == 0 and frescos,
    }
    e.setdefault("intentos", []).append(intento)
    # Se guardan los últimos 200: alcanza para contar el día y no crece sin fin.
    e["intentos"] = e["intentos"][-200:]

    if codigo == BLOQUEO or "ABORTO" in salida and "cort" in salida.lower():
        e["bloqueos_seguidos"] = int(e.get("bloqueos_seguidos", 0)) + 1
    elif codigo == 0:
        e["bloqueos_seguidos"] = 0

    # Regla 4: 3 bloqueos seguidos -> 3 horas de espera.
    if e["bloqueos_seguidos"] >= MAX_BLOQUEOS_SEGUIDOS:
        e["proximo_intento"] = (ahora_utc() + timedelta(hours=ESPERA_TRAS_BLOQUEO_H)
                                ).isoformat(timespec="seconds")
        e["resuelto"] = "bloqueos"
        return e, ("BLOQUEADO", f"3 bloqueos seguidos: se espera "
                               f"{ESPERA_TRAS_BLOQUEO_H} h")

    # Regla 1: completo (datos de hoy).
    if frescos:
        e["resuelto"] = "completo"
        e["proximo_intento"] = None
        return e, ("COMPLETO", f"datos de hoy ({f}), {productos} productos")

    # Regla 8: trajo algo pero de otra fecha -> se descarta.
    if codigo == 0 and not frescos:
        return e, ("FECHA AJENA", f"los datos son de {f or 'fecha desconocida'} "
                                 f"(hoy {hoy}): se descartan")

    # Regla 2: la corrida salió bien aunque la fecha no sea hoy.
    if codigo == 0:
        e["resuelto"] = "24h"
        return e, ("24 HORAS", "la corrida salió bien")

    # Regla 3: 12 intentos.
    if intentos_hoy(e) >= MAX_INTENTOS_DIA:
        e["resuelto"] = "12intentos"
        return e, ("12 INTENTOS", f"ya se intentó {intentos_hoy(e)} veces")

    # Fallo normal: se reintenta en 1 h.
    e["proximo_intento"] = (ahora_utc() + timedelta(hours=1)
                            ).isoformat(timespec="seconds")
    return e, ("SIGUE", f"fallo {codigo}: próximo intento en 1 h")


# ---------------------------------------------------------------- reporte

def texto_estado(e):
    hoy = hoy_mendoza()
    f = fecha_dato_jsonl()
    n = intentos_hoy(e)
    prox = proximo_permitido(e)
    lineas = [
        f"cola de Átomo · hoy {hoy}",
        f"  datos actuales: {contar_jsonl()} productos, fecha {f or '(sin archivo)'}",
        f"  frescos: {'SÍ' if f == hoy else 'NO'}",
        f"  intentos en 24 h: {n}/{MAX_INTENTOS_DIA}",
        f"  bloqueos seguidos: {e.get('bloqueos_seguidos', 0)}/{MAX_BLOQUEOS_SEGUIDOS}",
    ]
    if e.get("resuelto"):
        lineas.append(f"  resuelto: {e['resuelto']}")
    if prox:
        falta = (prox - ahora_utc()).total_seconds() / 60
        lineas.append(f"  próximo intento: {falta:+.0f} min "
                      f"({prox:%Y-%m-%d %H:%M} UTC)")
    else:
        lineas.append("  próximo intento: cuando toque")
    return "\n".join(lineas)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--correr-ahora", action="store_true",
                    help="aplica las reglas y, si toca, corre el scraper")
    ap.add_argument("--estado", action="store_true", help="muestra la cola")
    ap.add_argument("--reporte", action="store_true", help="estado en JSON")
    ap.add_argument("--reiniciar", action="store_true", help="borra el estado")
    ap.add_argument("--forzar", action="store_true",
                    help="ignora las reglas de espera (para probar a mano)")
    a = ap.parse_args()

    if a.reiniciar:
        for f in (ESTADO, BASE / "logs" / "cola_atomo.lock"):
            try:
                f.unlink()
                print(f"borrado {f.name}")
            except OSError:
                pass
        return 0

    e = leer_estado()

    if a.reporte:
        print(json.dumps({"estado": e, "ahora": ahora_utc().isoformat(timespec="seconds"),
                          "fecha_dato": fecha_dato_jsonl(),
                          "hoy": hoy_mendoza(),
                          "productos": contar_jsonl(),
                          "intentos_24h": intentos_hoy(e)}, ensure_ascii=False, indent=1))
        return 0

    if a.estado or not a.correr_ahora:
        print(texto_estado(e))
        return 0

    correr, motivo, codigo = decidir(e, forzar=a.forzar)
    if not correr:
        print(f"[CORTE] {motivo}")
        guardar_estado(e)
        return codigo

    # Regla 5: concurrencia.
    with Lock(BASE / "logs" / "cola_atomo.lock") as lk:
        if not getattr(lk, "tomado", False):
            print("[CORTE] CONCURRENCIA: ya hay un intento de Átomo en curso")
            return 2
        print(f"[>] {motivo}")
        cod, salida, seg = correr_intento()
        for ln in salida.strip().splitlines()[-25:]:
            print("    " + ln)
        e, (estado, detalle) = registrar(e, cod, seg, salida)
        guardar_estado(e)
        print(f"\n[{estado}] {detalle}  ({seg:.0f}s)")
        if estado == "COMPLETO":
            return 0
        if estado in ("24 HORAS",):
            return 0
        return 2


if __name__ == "__main__":
    sys.exit(main())
