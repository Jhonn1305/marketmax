"""http_rapido.py — capa HTTP compartida para los scrapers.

Por que existe: los tres scrapers abrian una conexion TLS nueva por pedido
(urllib no reutiliza conexiones). Cada handshake TLS cuesta entre 0.3s y 1s, y
los barridos hacen cientos de pedidos: era mas de la mitad del tiempo.

Aca cada hilo mantiene SU PROPIA conexion TLS y la reusa para todos los pedidos
que le toquen. Ademas:

  - reintentos con espera exponencial (429/5xx) y respeto de Retry-After
  - conexion nueva si el servidor la cierra o queda rota
  - contadores de pedidos/errores para los logs
  - `pedir_varios()`: descarga una lista de tareas en paralelo

Medido (1/12/2026) contra los tres supers:
  Jumbo   6 hilos -> 2.4 pag/s | 24 hilos -> 11.9 pag/s | 32 -> 12.5
  VEA     8 hilos -> 2.3 pag/s | 32 hilos -> 14.9 pag/s
  COTO    paginas de 1000: 39 pedidos = todo el catalogo (antes 387)

Ningun super bloqueo con uso moderado; COTO es el unico con latencia
irregular y es el que importa menos (39 pedidos en total).
"""
import http.client
import json
import threading
import time
import urllib.parse

__all__ = ["Sesion", "pedir_varios"]

_LOCK = threading.Lock()


class Sesion:
    """Una conexion TLS reutilizable por hilo.

    Uso:
        ses = Sesion("www.vea.com.ar", headers={...})
        datos, total = ses.json("/api/catalog_system/...")   # devuelve (obj, total)
        texto = ses.texto("/ruta")                            # cuerpo crudo

    No es segura para compartir entre hilos: cada worker crea la suya con
    `Sesion.como_este()` o pasando los mismos parametros. `pedir_varios()`
    se encarga de eso.
    """

    def __init__(self, host, headers=None, timeout=90, reintentos=3,
                 esperas=(3, 8, 20), verboso=True):
        self.host = host
        self.headers = dict(headers or {})
        self.timeout = timeout
        self.reintentos = reintentos
        self.esperas = esperas
        self.verboso = verboso
        self._conn = None
        self.ok = 0
        self.err = 0
        self.bytes = 0

    # ---- conexion ----
    def _abrir(self):
        if self._conn is None:
            self._conn = http.client.HTTPSConnection(self.host, timeout=self.timeout)
        return self._conn

    def _cerrar(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    # ---- pedido ----
    def texto(self, ruta, post=None):
        """GET/POST y devuelve el cuerpo como texto, o None si fallo."""
        for intento in range(self.reintentos):
            try:
                c = self._abrir()
                c.request("POST" if post else "GET", ruta, body=post,
                          headers=self.headers)
                r = c.getresponse()
                cuerpo = r.read()

                if r.status == 429 or r.status >= 500:
                    espera = self._espera(r, intento)
                    self._cerrar()
                    if self.verboso:
                        print(f"    [http] {r.status} -> reintento en {espera}s")
                    time.sleep(espera)
                    continue
                if r.status not in (200, 206):
                    self.err += 1
                    self._cerrar()
                    return None

                if r.will_close:
                    self._cerrar()

                with _LOCK:
                    self.ok += 1
                    self.bytes += len(cuerpo)
                try:
                    return cuerpo.decode("utf-8")
                except UnicodeDecodeError:
                    return cuerpo.decode("latin-1")
            except Exception as e:
                self.err += 1
                self._cerrar()
                if intento == self.reintentos - 1:
                    if self.verboso:
                        print(f"    [http] fallo final: {type(e).__name__} {e}")
                    return None
                time.sleep(self.esperas[min(intento, len(self.esperas) - 1)])
        return None

    def _pedir(self, ruta, post=None):
        """Como texto() pero devuelve (cuerpo, status, cabeceras).

        Las cabeceras hacen falta en VTEX: el total de resultados viene en
        `resources: 0-49/375675`, no en el cuerpo.
        """
        for intento in range(self.reintentos):
            try:
                c = self._abrir()
                c.request("POST" if post else "GET", ruta, body=post,
                          headers=self.headers)
                r = c.getresponse()
                cuerpo = r.read()
                cab = dict(r.getheaders())

                if r.status == 429 or r.status >= 500:
                    espera = self._espera(r, intento)
                    self._cerrar()
                    if self.verboso:
                        print(f"    [http] {r.status} -> reintento en {espera}s")
                    time.sleep(espera)
                    continue
                if r.status not in (200, 206):
                    self.err += 1
                    self._cerrar()
                    return None, r.status, cab

                if r.will_close:
                    self._cerrar()

                with _LOCK:
                    self.ok += 1
                    self.bytes += len(cuerpo)
                try:
                    txt = cuerpo.decode("utf-8")
                except UnicodeDecodeError:
                    txt = cuerpo.decode("latin-1")
                return txt, r.status, cab
            except Exception as e:
                self.err += 1
                self._cerrar()
                if intento == self.reintentos - 1:
                    if self.verboso:
                        print(f"    [http] fallo final: {type(e).__name__} {e}")
                    return None, 0, {}
                time.sleep(self.esperas[min(intento, len(self.esperas) - 1)])
        return None, 0, {}

    def total(self, ruta):
        """Total de resultados de una consulta VTEX catalog_system.

        Ese endpoint informa `resources: 0-49/375675`, o sea
        "esta pagina / el total". Se pide una pagina chica y se lee el numero
        de la derecha. Devuelve -1 si fallo y 0 si no hay resultados.

        OJO: ISearch (intelligent-search) NO manda `resources`; ahi el total
        viene en el cuerpo como `recordsFiltered`. Para esos casos usar
        `total_cuerpo()`.
        """
        _, _, cab = self._pedir(ruta)
        res = cab.get("resources") or cab.get("Resources") or ""
        if "/" not in res:
            return -1
        try:
            return int(res.rsplit("/", 1)[1])
        except (TypeError, ValueError):
            return -1

    def total_cuerpo(self, ruta):
        """Total de resultados leyendo `recordsFiltered` del JSON (ISearch)."""
        d = self.json(ruta)
        if not isinstance(d, dict):
            return -1
        v = d.get("recordsFiltered")
        return int(v) if isinstance(v, (int, float)) else -1

    def _espera(self, resp, intento):
        ra = resp.getheader("Retry-After")
        if ra:
            try:
                return min(int(ra), 60)
            except (TypeError, ValueError):
                pass
        return self.esperas[min(intento, len(self.esperas) - 1)]

    def json(self, ruta, post=None):
        """Como texto() pero parseado. Devuelve None si no se pudo."""
        t = self.texto(ruta, post=post)
        if t is None:
            return None
        try:
            return json.loads(t)
        except (TypeError, ValueError):
            return None

    def cerrar(self):
        self._cerrar()


def pedir_varios(host, headers, rutas, hilos=8, timeout=90, post=None):
    """Descarga varias rutas en paralelo, una conexion por hilo.

    Devuelve una lista con los cuerpos de TEXTO en el mismo orden que `rutas`.
    Las que fallan quedan en None (no rompe el barrido).
    """
    n = len(rutas)
    out = [None] * n
    if not n:
        return out
    i = [0]
    ilock = threading.Lock()

    def worker():
        ses = Sesion(host, headers=headers, timeout=timeout, verboso=False)
        try:
            while True:
                with ilock:
                    k = i[0]
                    if k >= n:
                        return
                    i[0] += 1
                out[k] = ses.texto(rutas[k], post=post)
        finally:
            ses.cerrar()

    hilos = max(1, min(hilos, n))
    ts = [threading.Thread(target=worker, daemon=True) for _ in range(hilos)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


def totales(host, headers, rutas, hilos=16, timeout=45, cuerpo=False):
    """Total de resultados de varias consultas VTEX en paralelo.

    `cuerpo=False` (defecto): lee el header `resources`, como catalog_system.
    `cuerpo=True`: lee `recordsFiltered` del JSON, como ISearch.

    Devuelve una lista de enteros en el mismo orden (-1 si fallo).
    """
    rutas = list(rutas)
    n = len(rutas)
    if not rutas:
        return []
    out = [0] * n
    i = [0]
    ilock = threading.Lock()

    def worker():
        ses = Sesion(host, headers=headers, timeout=timeout, verboso=False)
        try:
            while True:
                with ilock:
                    k = i[0]
                    if k >= n:
                        return
                    i[0] += 1
                out[k] = ses.total_cuerpo(rutas[k]) if cuerpo else ses.total(rutas[k])
        finally:
            ses.cerrar()

    hilos = max(1, min(hilos, n))
    ts = [threading.Thread(target=worker, daemon=True) for _ in range(hilos)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


