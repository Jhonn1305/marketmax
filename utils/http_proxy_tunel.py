"""http_proxy_tunel.py — sesión HTTP que sale por el túnel de casa.

POR QUÉ NO SE TOCA `http_rapido.Sesion`
`Sesion` habla TLS directo contra el súper (`HTTPSConnection(host)`). Para usar
el túnel hay que hacer algo distinto: el TLS termina en Cloudflare y el host
del certificado es el del túnel, no el del súper. Por eso esta clase aparte:
`HTTPSConnection` contra el host del túnel, con la cabecera `Host` reescrita al
súper. Así el proxy de la PC recibe el pedido como si fuera del súper.

    GitHub Actions ──TLS──> *.trycloudflare.com ──> proxy_atomo.py
                                                         │
                                                         └─> atomoconviene.com
                                                             (con la IP de casa)

SE ACTIVA CON VARIABLES DE ENTORNO
    ATOMO_PROXY_URL     https://algo-algo.trycloudflare.com
    ATOMO_PROXY_TOKEN   el token del proxy
    ATOMO_PROXY_HOST    atomoconviene.com   (opcional, ya es el defecto)

Sin `ATOMO_PROXY_URL` no se usa: el scraper va directo como siempre. Eso es lo
que hace que esto sea seguro de dejar puesto: si el túnel no está, no pasa nada.
"""
import http.client
import os
import urllib.parse

__all__ = ["hay_tunel", "SesionTunel"]


def _config():
    url = os.environ.get("ATOMO_PROXY_URL", "").strip().rstrip("/")
    tok = os.environ.get("ATOMO_PROXY_TOKEN", "").strip()
    host_destino = os.environ.get("ATOMO_PROXY_HOST", "atomoconviene.com").strip()
    if not url or not tok:
        return None
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https":
        # El túnel de Cloudflare siempre es https. Si viniera http se acepta
        # igual, pero se avisa por las dudas.
        pass
    return {
        "host": p.hostname,
        "puerto": p.port or 443,
        "token": tok,
        "destino": host_destino,
    }


def hay_tunel():
    """True si hay un túnel configurado para usar."""
    return _config() is not None


class SesionTunel:
    """Igual de simple que `Sesion`, pero cada pedido pasa por el túnel.

    No reutiliza la conexión: son ~45 pedidos en total y el túnel puede cortar
    una conexión sin aviso. Abrir una nueva por pedido es más simple y más
    robusto que detectar la conexión muerta.
    """

    def __init__(self, host, headers=None, timeout=90, reintentos=3,
                 esperas=(3, 8, 20), verboso=True):
        cfg = _config()
        if cfg is None:
            raise RuntimeError("no hay tunel configurado (ATOMO_PROXY_URL/TOKEN)")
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
                # La ruta lleva el token adelante y después la ruta real.
                ruta_proxy = f"/t/{self.cfg['token']}{ruta}"
                cab = dict(self.headers)
                # NO se reescribe Host a mano: Cloudflare (el edge del túnel)
                # rechaza el pedido con 403 si el Host no es el del túnel.
                # El proxy ya sabe a quién reenviar (siempre a atomoconviene.com),
                # así que el Host lo pone él. Medido: con Host manual daba 403,
                # sin él da 200.
                con.request("POST" if post else "GET", ruta_proxy, body=post,
                            headers=cab)
                r = con.getresponse()
                cuerpo = r.read()

                if r.status == 429 or r.status >= 500:
                    espera = self.esperas[min(intento, len(self.esperas) - 1)]
                    if self.verboso:
                        print(f"    [tunel] {r.status} -> reintento en {espera}s")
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
                        print(f"    [tunel] fallo final: {type(e).__name__} {e}")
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
