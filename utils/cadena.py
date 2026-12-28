"""cadena.py - corre los scrapers con reintentos, reanudacion y diagnostico.

QUE HACE
Ejecuta una lista de etapas (scrapers + carga). Si una etapa falla:

  1. NO corta la cadena: guarda lo que ya consiguio y sigue con la proxima.
  2. La etapa fallida se vuelve a intentar AL FINAL de la fila.
  3. Cada reintento reanuda desde donde quedo (ver utils/checkpoint.py): los
     scrapers escriben a un `.parcial` y solo lo consolidan si terminan bien.
  4. Si despues de N intentos sigue fallando, la cadena termina con error,
     dejando el catalogo anterior intacto y un diagnostico legible.

DIAGNOSTICO
Todo queda en `logs/cadena_<fecha>.log` y en `logs/cadena_<fecha>.json`:
por etapa, duracion, codigo de salida, intentos y las ultimas lineas de error.

USO
    python utils\\cadena.py                # todas las etapas
    python utils\\cadena.py --solo coto     # una sola (para probar)

Cada etapa tiene su `--check` opcional: un comando que dice si la salida esta
completa. Si no se define, alcanza con que el proceso devuelva 0.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
PY = sys.executable
LOG_DIR = BASE / "logs"

# nombre, archivo, intentos extra, dependencias (etapas que deben haber ido bien)
ETAPAS = [
    # El 4to campo es el `--check`: se corre DESPUES del scraper y, si falla, la
    # etapa se marca FALLIDA aunque el proceso haya salido con 0. Sin esto, un
    # catalogo vacio pasaba como "OK" (paso el 8/12 con VEA: 0 filas, marcado OK).
    ("vea_catalogo", "VEA/VEA.py", 2, (), "vea"),
    ("vea_promos", "VEA/VEA_promotions.py", 2, ("vea_catalogo",), "vea_promos"),
    ("coto", "COTO/COTO.py", 2, (), "coto"),
    ("jumbo_catalogo", "JUMBO/Jumbo.py", 2, (), "jumbo"),
    ("jumbo_promos", "JUMBO/Jumbo_promotions.py", 2, ("jumbo_catalogo",), "jumbo_promos"),
    # Carrefour trae catalogo y promociones en la misma pasada (las promos
    # vienen dentro del catalogo: tarjetas de credito y 2do al X%).
    ("carrefour", "CARREFOUR/Carrefour.py", 2, (), "carrefour"),
    # Atomo: 1 intento extra nada mas. Si nos bloquea la IP (corta el puerto 443
    # por ~3 a 19 min), reintentar enseguida solo alarga el bloqueo. El propio
    # scraper avisa y deja el avance en atomo_parcial.jsonl para --continuar.
    # La cola horaria (utils/cola_atomo.py) es la que insiste fuera de la cadena.
    ("atomo", "ATOMO/Atomo.py", 1, (), "atomo"),
    # Fravega es sombra: job_tienda la pide con --solo, pero la cadena diaria
    # la excluye (ver filtro de etapas sombra en main).
    ("fravega", "FRAVEGA/Fravega.py", 0, (), None),
    ("carga", "db/load.py", 1, (), None),
    # Ultima etapa: changelog del dia contra la corrida anterior + control de
    # integridad. Si algun super trajo poco, esta etapa devuelve 1 y la cadena
    # NO se da por buena: sus precios no se pueden mostrar.
    ("informe", "utils/informe.py", 0, ("carga",), None),
    # Regenera el visor "Revisar productos invalidos" con la base del dia
    # (seccion 59). Antes era una foto del 4/12 que nadie volvia a armar,
    # porque el script que la generaba no estaba en el repo.
    # NO puede romper la cadena: si falla (por ejemplo, no existe la carpeta de
    # Herramientas), la corrida sigue. La correcion de datos ya termino.
    ("visor", "utils/generar_invalidos.py", 0, ("carga",), None),
]


class Etapa:
    # Cuando es True, la salida completa se muestra en la consola en vez de
    # guardarse solo para los errores. Lo usa la etapa `informe`.
    VERBOSA = {"informe"}

    def __init__(self, nombre, archivo, intentos_extra, deps, check=None):
        self.nombre = nombre
        self.archivo = archivo
        self.intentos = 1 + intentos_extra
        self.deps = deps
        # Nombre del catalogo que verifica `utils/verificar_catalogo.py`.
        # None = esta etapa no tiene catalogo propio (carga, informe).
        self.check = check
        self.intentos_usados = 0
        self.ok = False
        self.duracion = 0.0
        self.codigo = None
        self.ultimo_error = ""
        self.salida = ""

    def verificar_salida(self):
        """Corre el `--check` de la etapa. Devuelve (ok, motivo)."""
        try:
            r = subprocess.run(
                [PY, "-u", str(BASE / "utils" / "verificar_catalogo.py"), self.check],
                cwd=str(BASE), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=120,
            )
            motivo = (r.stdout or r.stderr or "").strip()
            return r.returncode == 0, motivo or "(sin salida)"
        except (OSError, subprocess.SubprocessError) as e:
            return False, f"no se pudo verificar el catalogo: {e}"

    def correr(self, en_vivo=True):
        """Corre la etapa. `en_vivo` transmite la salida mientras corre.

        ANTES se usaba `capture_output=True`: la salida de cada scraper quedaba
        escondida dentro del proceso hasta que terminaba. La ventana de la
        actualizacion parecia colgada durante 2-15 minutos, y cerrarla mataba
        la corrida con 0xC000013A (paso el 4/12 a las 08:02).

        Ahora se lee la salida linea por linea y se imprime al instante, sin
        perderla: se acumula igual en `self.salida` para el diagnostico.
        """
        self.intentos_usados += 1
        t0 = time.time()
        lineas = []
        try:
            p = subprocess.Popen(
                [PY, "-u", str(BASE / self.archivo)],
                cwd=str(BASE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
            ultimo = time.time()
            for linea in p.stdout:
                lineas.append(linea)
                if en_vivo:
                    print("    " + linea.rstrip(), flush=True)
                ultimo = time.time()
                if time.time() - t0 > 3600:
                    p.kill()
                    self.codigo = "timeout"
                    self.ok = False
                    break
            p.wait()
            if self.codigo != "timeout":
                self.codigo = p.returncode
                self.ok = p.returncode == 0
                # Un proceso que sale con 0 NO garantiza que haya traido algo.
                # El 8/12 VEA salio con 0 y dejo 0 filas. El `--check` se corre
                # igual que el scraper y decide si la salida sirve.
                if self.ok and self.check:
                    self.ok, motivo = self.verificar_salida()
                    lineas.append(("[check] " + motivo + "\n"))
                    if en_vivo:
                        print("    [check] " + motivo, flush=True)
                    if not self.ok:
                        self.ultimo_error = motivo
            else:
                lineas.append("la etapa supero 1 hora\n")
        except Exception as e:  # noqa: BLE001
            self.codigo = f"error: {type(e).__name__}"
            self.ok = False
            lineas.append(f"{type(e).__name__}: {e}\n")
        self.duracion += time.time() - t0
        self.salida = "".join(lineas)

        if not self.ok:
            # Guardar el final de la salida: ahi esta el motivo real.
            utile = [l for l in self.salida.splitlines() if l.strip()]
            self.ultimo_error = "\n".join(utile[-12:])[-2000:]
        return self.ok


def ultimo_diagnostico():
    """El informe de la corrida anterior, o None.

    `logs/cadena_*.json` se escribe SIEMPRE al final de cada corrida (aunque
    falle) con el estado de cada etapa. Es lo que permite retomar sabiendo qué
    salió bien y qué no, sin volver a hacer todo.
    """
    archivos = sorted(LOG_DIR.glob("cadena_*.json"), key=lambda p: p.stat().st_mtime)
    if not archivos:
        return None
    try:
        d = json.loads(archivos[-1].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    d["_archivo"] = archivos[-1].name
    return d


def plan_de_retomada(plan, informe):
    """Qué etapas correr para completar la corrida anterior, y qué se saltea.

    REGLA (lo que pidió Juan, sección 58):
      - Las etapas que salieron OK en la corrida anterior NO se repiten: sus
        catálogos ya están consolidados en disco.
      - Se corren las que fallaron, más `carga` e `informe`, que dependen de lo
        nuevo y tienen que volver a correr para que la base y el paquete tomen
        los datos recién traídos.
      - Si NO hay informe (primera corrida del día), se corre todo.

    Devuelve (a_correr, salteadas, motivo).
    """
    if not informe:
        return plan, [], "sin diagnóstico previo: se corre todo"
    hechas = {e["nombre"] for e in informe.get("etapas", [])
              if e.get("ok") is True}
    # `carga` e `informe` SIEMPRE se repiten: son las que leen los catálogos.
    # `visor` también: regenera el HTML con la base del día, y si se saltea
    # queda mostrando lo de la corrida anterior.
    obligatorias = {"carga", "informe", "visor"}
    a_correr, salteadas = [], []
    for et in plan:
        if et.nombre in hechas and et.nombre not in obligatorias:
            salteadas.append(et)
        else:
            a_correr.append(et)
    motivo = (f"retomando {informe.get('_archivo', '?')}: "
              f"{len(salteadas)} etapas ya estaban OK")
    return a_correr, salteadas, motivo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", help="correr solo esta etapa")
    ap.add_argument("--retomar", action="store_true",
                    help="correr sólo lo que la corrida anterior no pudo, "
                         "salteando las etapas que ya salieron bien")
    args = ap.parse_args()

    LOG_DIR.mkdir(exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOG_DIR / f"cadena_{sello}.log"
    json_path = LOG_DIR / f"cadena_{sello}.json"

    logf = log_path.open("w", encoding="utf-8")

    def log(m):
        print(m, flush=True)
        logf.write(m + "\n")
        logf.flush()

    plan = [Etapa(*e) for e in ETAPAS]
    if args.solo:
        plan = [e for e in plan if e.nombre == args.solo]
    else:
        # Las tiendas en modo sombra no entran en la actualizacion publica.
        # Solo corren cuando se piden explicitamente con --solo <etapa>.
        try:
            from tiendas import cargar_tiendas
            sombra = {str(etapa) for t in cargar_tiendas()
                      if (t.get("modo") or "publicado") != "publicado"
                      for etapa in (t.get("etapas") or [])}
        except Exception:
            sombra = {"fravega"}
        plan = [e for e in plan if e.nombre not in sombra]

    salteadas_por_retomar = []
    if args.retomar and not args.solo:
        plan, salteadas_por_retomar, motivo = plan_de_retomada(
            plan, ultimo_diagnostico())
        log(f"[RETOMAR] {motivo}")
        for et in salteadas_por_retomar:
            log(f"           {et.nombre}: ya estaba OK, no se repite")

    log("=" * 70)
    log(f"CADENA {datetime.now():%Y-%m-%d %H:%M:%S} | {len(plan)} etapas")
    log("=" * 70)
    # Se muestra el plan COMPLETO antes de empezar: si la ventana queda quieta
    # un rato, se ve que hay 9 etapas y en cual esta.
    for i, et in enumerate(plan, 1):
        log(f"  {i}. {et.nombre}" + (
            f"   (depende de {', '.join(et.deps)})" if et.deps else ""))
    log("")

    t_total = time.time()
    por_nombre = {}
    hechas = [0]

    def cabecera(et):
        hechas[0] += 1
        faltan_min = (len(plan) - hechas[0]) * 2
        log("")
        log(f"[{hechas[0]}/{len(plan)}] {et.nombre.upper()}  ({et.archivo})")
        log(f"        ~{faltan_min} min restantes despues de esta etapa")

    # ---- pasada principal: nunca corta por un fallo ----
    for et in plan:
        faltan = [d for d in et.deps if d in por_nombre and not por_nombre[d].ok]
        if faltan:
            log(f"[SALTO] {et.nombre}: depende de {', '.join(faltan)}, que fallo")
            et.codigo = "salteada"
            por_nombre[et.nombre] = et
            continue
        cabecera(et)
        ok = et.correr()
        estado = "OK" if ok else f"FALLO (codigo {et.codigo})"
        log(f"    ==> {estado} en {et.duracion:.1f}s")
        if not ok and et.nombre not in et.VERBOSA:
            log("    " + et.ultimo_error.replace("\n", "\n    ")[:1200])
        por_nombre[et.nombre] = et

        # Si una etapa de catalogo falla, sus promociones ya no tienen sentido.
        if not ok:
            for otra in plan:
                if et.nombre in otra.deps:
                    otra.codigo = "salteada"
                    por_nombre[otra.nombre] = otra

    # ---- reintentos al final de la fila ----
    fallidas = [et for et in plan if not et.ok and et.codigo != "salteada"]
    vuelta = 0
    while fallidas and vuelta < 3:
        vuelta += 1
        log("")
        log(f"--- REINTENTO {vuelta}: {', '.join(e.nombre for e in fallidas)} ---")
        for et in list(fallidas):
            if et.intentos_usados >= et.intentos:
                log(f"[x] {et.nombre}: se agotaron los {et.intentos} intentos")
            else:
                faltan = [d for d in et.deps if d in por_nombre and not por_nombre[d].ok]
                if faltan:
                    log(f"[x] {et.nombre}: no se puede reintentar, falta {', '.join(faltan)}")
                else:
                    log(f"[>] {et.nombre}: intento {et.intentos_usados + 1}/{et.intentos}")
                    tiempo_de_espera = 30 if et.intentos_usados > 1 else 10
                    log(f"    esperando {tiempo_de_espera}s antes de reintentar...")
                    time.sleep(tiempo_de_espera)
                    ok = et.correr()
                    log(f"    ==> {'OK' if ok else 'FALLO'} en {et.duracion:.1f}s")
                    if not ok and et.nombre not in et.VERBOSA:
                        log("    " + et.ultimo_error.replace("\n", "\n    ")[:1200])
                    fijas = [x for x in plan if x.ok and et.nombre in x.deps and x.codigo == "salteada"]
                    for x in fijas:
                        log(f"[>] {x.nombre}: se reintenta porque depende de {et.nombre}")
                        x.codigo = None
                        x.ok = x.correr()
                        log(f"    {'OK' if x.ok else 'FALLO'} en {x.duracion:.1f}s")
            fallidas = [e for e in plan if not e.ok and e.codigo != "salteada"]

    por_nombre = {e.nombre: e for e in plan}

    # ---- informe ----
    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    for et in plan:
        if et.codigo == "salteada":
            log(f"  {et.nombre:18} SALTEADA (dependencia rota)")
        elif et.ok:
            log(f"  {et.nombre:18} OK        {et.duracion:6.1f}s  ({et.intentos_usados} intento/s)")
        else:
            log(f"  {et.nombre:18} FALLO     codigo={et.codigo}  "
                f"({et.intentos_usados} intento/s)")
    total = time.time() - t_total
    log(f"\nTOTAL {total:.1f}s ({total / 60:.1f} min)")

    # ---- cola de Atomo ----
    # Si Atomo fallo en la cadena (tipicamente por bloqueo de IP), la cola
    # horaria lo reintenta fuera de esta corrida. Se deja preparado el estado
    # para que la primera hora sepa que ya hubo un intento y cuantos bloqueos.
    atomo = por_nombre.get("atomo")
    if atomo is not None:
        try:
            r = subprocess.run(
                [PY, "-u", str(BASE / "utils" / "cola_atomo.py"), "--estado"],
                cwd=str(BASE), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60,
            )
            log("")
            log("--- cola de Atomo ---")
            for ln in (r.stdout or "").strip().splitlines():
                log("  " + ln)
            if not atomo.ok:
                log("  [!] Atomo fallo en esta corrida: la cola horaria lo reintenta.")
                log("      A mano:  python utils\\cola_atomo.py --correr-ahora")
        except (OSError, subprocess.SubprocessError):
            pass

    # ---- diagnostico para el archivo ----
    informe = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "duracion_s": round(total, 1),
        "todo_ok": all(e.ok for e in plan),
        "etapas": [{
            "nombre": e.nombre, "archivo": e.archivo,
            "ok": e.ok, "codigo": e.codigo,
            "intentos": e.intentos_usados, "duracion_s": round(e.duracion, 1),
            "ultimo_error": e.ultimo_error,
        } for e in plan],
    }
    json_path.write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Diagnostico: {json_path.name}")

    if not informe["todo_ok"]:
        log("")
        log("[AVISO] Alguna etapa fallo. Los catalogos que ya estaban NO se tocaron;")
        log("        la proxima corrida reanuda solo lo que quedo pendiente.")
        logf.close()
        return 1
    logf.close()
    return 0
if __name__ == "__main__":
    sys.exit(main())
