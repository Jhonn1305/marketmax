"""Carrefour, paso 1: estado real del sitio HOY.

La sonda vieja dice que Carrefour es VTEX + Cloudflare Turnstile y que anda con
curl_cffi impersonate="chrome". Antes de programar nada hay que confirmar:

  1. Que el arbol de categorias responda (y cuantas trae).
  2. Que el catalogo responda y CUAL ES EL TOTAL real.
  3. Que `sc` acepta: en VEA hace falta (34), en Jumbo da 400.
  4. Que pasa con urllib vs curl_cffi (el bloqueo de Cloudflare).
  5. Si la "Test Category" sigue ahi.

Todo se mide; de aca salen los numeros que van a los comentarios del scraper.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DOMINIO = "www.carrefour.com.ar"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
SENALES = ("just a moment", "cf-chl", "turnstile", "attention required",
           "<title>access denied", "challenge-platform", "ddos")


def bloqueo(txt):
    bajo = (txt or "")[:40000].lower()
    return next((s for s in SENALES if s in bajo), None)


def con_curl(url, headers=None):
    from curl_cffi import requests as cffi
    h = {"User-Agent": UA, "Accept": "application/json, text/html, */*"}
    if headers:
        h.update(headers)
    t0 = time.time()
    r = cffi.get(url, headers=h, impersonate="chrome", timeout=30)
    return r.status_code, r.text, time.time() - t0, dict(r.headers)


def con_urllib(url, headers=None):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace"), time.time() - t0, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), time.time() - t0, dict(e.headers)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}", time.time() - t0, {}


def probar(nombre, url, fn, headers=None):
    try:
        st, txt, dt, cab = fn(url, headers)
    except Exception as e:
        print(f"  {nombre:34} EXCEPCION {type(e).__name__}: {str(e)[:80]}")
        return None, None, {}
    marca = bloqueo(txt)
    res = cab.get("resources") or cab.get("Resources") or ""
    extra = f" resources={res}" if res else ""
    print(f"  {nombre:34} {dt:5.2f}s HTTP {st} {len(txt or ''):>8} B{extra}"
          + (f"  <-- BLOQUEO ({marca})" if marca else ""))
    return st, txt, cab


if __name__ == "__main__":
    base = f"https://{DOMINIO}"
    print(f"=== {DOMINIO} ===")
    print("\n--- 1. arbol de categorias ---")
    st, txt, _ = probar("curl_cffi chrome", f"{base}/api/catalog_system/pub/category/tree/3", con_curl)
    if st == 200 and txt:
        try:
            arbol = json.loads(txt)
            print(f"  categorias de nivel 1: {len(arbol)}")
            for n in arbol[:6]:
                hijos = len(n.get("children") or [])
                print(f"    id={str(n.get('id')):<8} {str(n.get('name'))[:40]:40} hijos={hijos}")
        except ValueError:
            print(f"  no es JSON: {txt[:160]}")
    probar("urllib (sin camuflaje)", f"{base}/api/catalog_system/pub/category/tree/3", con_urllib)

    print("\n--- 2. catalogo: total sin sc y con sc ---")
    CS = "/api/catalog_system/pub/products/search"
    probar("sin sc", f"{base}{CS}?_from=0&_to=4", con_curl)
    for sc in ("1", "2", "3", "4"):
        probar(f"sc={sc}", f"{base}{CS}?_from=0&_to=4&sc={sc}", con_curl)

    print("\n--- 3. la home ---")
    probar("home", f"{base}/", con_curl)
    probar("home urllib", f"{base}/", con_urllib)
