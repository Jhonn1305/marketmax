"""Sonda: que hace falta de verdad para /_v/search-promotions?

Se prueba, con un lote chico de SKUs reales:
  1. curl_cffi con impersonate (lo que usa hoy)
  2. curl_cffi sin impersonate
  3. urllib (para confirmar el 502 que dice el comentario)
  4. tamano maximo de lote que acepta cada super
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from curl_cffi import requests

BASE = Path(__file__).resolve().parent.parent.parent

# --- VEA ---
vea_state = json.loads((BASE / "VEA" / "vea_session.json").read_text(encoding="utf-8"))
vea_cookies = [c for c in vea_state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
VEA_H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/",
    "Origin": "https://www.vea.com.ar",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Cookie": "; ".join(f"{c['name']}={c['value']}" for c in vea_cookies),
}
VEA_URL = "https://www.vea.com.ar/_v/search-promotions"
VEA_SELLER = "jumboargentinav171sarmientoyalen"

JUM_H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/",
    "Origin": "https://www.jumbo.com.ar",
}
JUM_URL = "https://www.jumbo.com.ar/_v/search-promotions"
JUM_SELLER = "jumboargentinaj5202martinez"


def skus_de(archivo, campo, n=40):
    out = []
    with open(archivo, encoding="utf-8") as f:
        for linea in f:
            o = json.loads(linea)
            if not o.get("available"):
                continue
            v = str(o.get(campo) or "").strip()
            if v.isdigit():
                out.append(v)
            if len(out) >= n:
                break
    return out


def probar(nombre, fn):
    t0 = time.time()
    try:
        st, txt, ncuerpo = fn()
        dt = time.time() - t0
        print(f"  {nombre:34} {dt:5.2f}s status={st} bytes={ncuerpo}")
        return st, txt
    except Exception as e:
        dt = time.time() - t0
        print(f"  {nombre:34} {dt:5.2f}s EXCEPCION {type(e).__name__}: {str(e)[:80]}")
        return None, None


if __name__ == "__main__":
    skus_vea = skus_de(BASE / "VEA" / "vea_catalogo_v4.jsonl", "item_id")
    skus_jum = skus_de(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", "sku")
    print(f"SKUs de prueba: VEA={len(skus_vea)} Jumbo={len(skus_jum)}\n")

    print("=== VEA ===")
    probar("curl_cffi impersonate=chrome", lambda: (
        lambda r: (r.status_code, r.text, len(r.content)))(
        requests.post(VEA_URL, json={"seller": VEA_SELLER, "skus": skus_vea},
                      impersonate="chrome", headers=VEA_H, timeout=60)))
    probar("curl_cffi SIN impersonate", lambda: (
        lambda r: (r.status_code, r.text, len(r.content)))(
        requests.post(VEA_URL, json={"seller": VEA_SELLER, "skus": skus_vea},
                      headers=VEA_H, timeout=60)))

    def vea_urllib():
        req = urllib.request.Request(
            VEA_URL,
            data=json.dumps({"seller": VEA_SELLER, "skus": skus_vea}).encode(),
            headers=VEA_H, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            return r.status, b.decode(), len(b)
        except urllib.error.HTTPError as e:
            return e.code, e.read()[:120].decode("utf-8", "replace"), 0
    probar("urllib plano", vea_urllib)

    print("\n=== JUMBO ===")
    probar("curl_cffi impersonate=chrome", lambda: (
        lambda r: (r.status_code, r.text, len(r.content)))(
        requests.post(JUM_URL, json={"seller": JUM_SELLER, "skus": skus_jum},
                      impersonate="chrome", headers=JUM_H, timeout=60)))
    probar("curl_cffi SIN impersonate", lambda: (
        lambda r: (r.status_code, r.text, len(r.content)))(
        requests.post(JUM_URL, json={"seller": JUM_SELLER, "skus": skus_jum},
                      headers=JUM_H, timeout=60)))
