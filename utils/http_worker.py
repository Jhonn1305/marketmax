"""http_worker.py — sesion HTTP que pide Atomoconviene a traves del Worker.

POR QUE EXISTE (seccion 81)
  Atomo le bloquea la IP a GitHub Actions. Hasta ahora se usaba el tunel de
  casa (utils/http_proxy_tunel.py + utils/tunel_atomo.py + el Guardian en la
  PC). Eso obligaba a que la PC estuviera prendida.

  Se midio (seccion 80): la salida de Cloudflare SI pasa el bloqueo de
  atomoconviene (4/4, ~754 KB por pagina). Entonces el Worker de alertas hace
  de proxy: `GET https://<worker>/proxy/<token>/atomo-ecommerce/...` devuelve
  el HTML. No hace falta la PC.

  Se elige esta sesion si hay `ATOMO_WORKER_URL` + `ATOMO_WORKER_TOKEN` (o
  `ATOMO_HTTP_TOKEN`). Si no, `Atomo.py` cae a `SesionTunel` (tunel de casa)
  o directo, como antes.

FORMATO DE LA URL
  El proxy del Worker es `GET /proxy/{token}{ruta}` -> el token va en la ruta,
  igual que el proxy de casa (`/t/{token}{ruta}`). Asi no dependemos de
  cabeceras CORS ni de Host (el Worker arma el Host del destino).
"""
import http.client
import os
import urllib.parse

__all__ = ["hay_worker", "SesionWorker"]


def _config():
    url = (os.environ.get("ATOMO_WORKER_URL", "") or
           os.environ.get("ATOMO_WORKER", "")).strip().rstrip("/")
    tok = (os.environ.get("ATOMO_WORKER_TOKEN", "") or
           os.environ.get("ATOMO_HTTP_TOKEN", "")).strip()
    if not url or not tok:
        # tambien acepta que ATOMO_PROXY_URL apunte al Worker (cuando se retire
        # el tunel de casa: el mismo secreto puede ser la URL del Worker).
        url = os.environ.get("ATOMO_PROXY_URL", "").strip().rstrip("/")
        tok = os.environ.get("ATOMO_PROXY_TOKEN", "").strip()
        if "workers.dev" not in url:
            return None
    p = urllib.parse.urlsplit(url)
    if not p.hostname:
        return None
    return {
        "host": p.hostname,
        "puerto": p.port or 443,
        "token": tok,
    }


def hay_worker():
    """True si hay un Worker configurado para pedir Atomoconviene."""
    return _config() is not None


class SesionWorker:
    """Igual que `SesionTunel`, pero el proxy es el Worker (siempre arriba)."""

    def __init__(self, host, headers=None, timeout=90, reintentos=3,
                 esperas=(3, 8, 20), verboso=True):
        cfg = _config()
        if cfg is None:
            raise RuntimeError("no hay worker configurado (ATOMO_WORKER_URL/TOKEN)")
        self.cfg = cfg
        self.host = host
        self.headers = dict(headers or {})
        self.timeout = timeout
        self.reintentos = reintentos
        self.esperas = esperas
        self.verboso = verboso
        self.ok = 0
        self.err = 0
        self.bytes = 0

    def texto(self, ruta, post=None):
        import time

        for intento in range(self.reintentos):
            con = None
            try:
                con = http.client.HTTPSConnection(
                    self.cfg["host"], self.cfg["puerto"], timeout=self.timeout)
                ruta_proxy = f"/proxy/{self.cfg['token']}{ruta}"
                cab = dict(self.headers)
                con.request("POST" if post else "GET", ruta_proxy, body=post,
                            headers=cab)
                r = con.getresponse()
                cuerpo = r.read()

                if r.status == 429 or r.status >= 500:
                    espera = self.esperas[min(intento, len(self.esperas) - 1)]
                    if self.verboso:
                        print(f"    [worker] {r.status} -> reintento en {espera}s")
                    time.sleep(espera)
                    continue
                if r.status not in (200, 206):
                    self.err += 1
                    return None

                self.ok += 1
                self.bytes += len(cuerpo)
                try:
                    return cuerpo.decode("utf-8")
                except UnicodeDecodeError:
                    return cuerpo.decode("latin-1")
            except Exception as e:  # noqa: BLE001
                self.err += 1
                if intento == self.reintentos - 1:
                    if self.verboso:
                        print(f"    [worker] fallo final: {type(e).__name__} {e}")
                    return None
                time.sleep(self.esperas[min(intento, len(self.esperas) - 1)])
            finally:
                if con is not None:
                    try:
                        con.close()
                    except Exception:  # noqa: BLE001
                        pass
        return None

    def json(self, ruta, post=None):
        import json
        t = self.texto(ruta, post=post)
        if t is None:
            return None
        try:
            return json.loads(t)
        except (TypeError, ValueError):
            return None

    def cerrar(self):
        pass
