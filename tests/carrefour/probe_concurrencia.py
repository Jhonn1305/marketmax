"""Carrefour, paso 10: el riesgo real. Cloudflare y la concurrencia.

La documentacion vieja decia: "Cloudflare puede endurecer el challenge cuando
detecta scraping. Hoy pasa, mañana puede no pasar." Ese es el riesgo abierto.

Se mide lo mismo que en los otros supers, pero mirando especificamente si
aparece un challenge:
  1. cuantos pedidos seguidos aguanta sin pedir challenge
  2. concurrencia: 4, 8, 16 hilos
  3. si el `cf_clearance` hace falta o alcanza con el segmento
  4. cuantas veces aparece HTML en vez de JSON (senal de challenge)

Devuelve JSON para que la prueba quede reproducible.
"""
import base64
import json
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def url(desde, hasta=None):
    hasta = hasta if hasta is not None else desde + 49
    return CS + f"?_from={desde}&_to={hasta}&sc=1&fq=" + urllib.parse.quote(
        "P:[1 TO 99999999]", safe=":[]")


def es_html(txt):
    if not txt:
        return False
    t = txt.lstrip()[:200].lower()
    return t.startswith("<!doctype html") or t.startswith("<html") or "just a moment" in t


def un_pedido(args):
    desde, ses = args
    t0 = time.time()
    try:
        txt, st, cab = ses._pedir(url(desde))
    except Exception as e:
        return {"desde": desde, "ok": False, "error": type(e).__name__, "dt": time.time() - t0}
    dt = time.time() - t0
    if txt is None:
        return {"desde": desde, "ok": False, "status": st, "dt": dt}
    if es_html(txt):
        return {"desde": desde, "ok": False, "challenge": True, "status": st, "dt": dt}
    try:
        n = len(json.loads(txt))
    except ValueError:
        return {"desde": desde, "ok": False, "json_invalido": True, "status": st, "dt": dt}
    return {"desde": desde, "ok": n > 0, "n": n, "status": st, "dt": dt}


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}

    # Con y sin cf_clearance, para saber si hace falta
    for etiqueta, extra in (("con cf_clearance", f"; cf_clearance={cookies.get('cf_clearance','')}"),
                            ("sin cf_clearance", "")):
        H = {"User-Agent": UA, "Accept": "application/json",
             "Cookie": f"vtex_session={cookies['vtex_session']}; "
                       f"vtex_segment={segmento(REGION_MZ)}{extra}"}
        ses = Sesion(HOST, headers=H, timeout=45, verboso=False)
        before = ses.ok
        r = un_pedido((0, ses))
        ses.cerrar()
        print(f"  {etiqueta:20} -> {r}")

    print("\n=== concurrencia: 60 paginas por nivel de hilos ===")
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}
    resumen = []
    for hilos in (1, 4, 8, 16, 24):
        sesiones = [Sesion(HOST, headers=H, timeout=45, verboso=False) for _ in range(hilos)]
        tareas = [(i * 50, sesiones[i % hilos]) for i in range(60)]
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=hilos) as ex:
            res = list(ex.map(un_pedido, tareas))
        dt = time.time() - t0
        for s in sesiones:
            s.cerrar()
        ok = sum(1 for r in res if r.get("ok"))
        challenges = sum(1 for r in res if r.get("challenge"))
        errores = sum(1 for r in res if not r.get("ok") and not r.get("challenge"))
        prod = sum(r.get("n", 0) for r in res)
        print(f"  hilos={hilos:<3} {dt:6.2f}s ok={ok}/60 challenge={challenges} "
              f"otros_errores={errores} productos={prod} -> {prod / dt:6.1f} prod/s")
        resumen.append({"hilos": hilos, "segundos": round(dt, 2), "ok": ok,
                        "challenge": challenges, "errores": errores, "productos": prod})

    Path(__file__).resolve().parent.joinpath("resultado_concurrencia.json").write_text(
        json.dumps(resumen, indent=1), encoding="utf-8")
    print("\nguardado resultado_concurrencia.json")
