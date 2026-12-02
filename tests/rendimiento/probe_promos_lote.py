"""Sonda: limites reales de /_v/search-promotions (lote y concurrencia).

Se prueba:
  1. lote maximo que acepta cada super (200, 500, 1000, 2000, 5000, 10000)
  2. si el resultado es identico entre metodos (ya visto con 40 SKUs)
  3. concurrencia: 4/8/16 POST simultaneos
  4. de donde venia el 502: seller equivocado?
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from curl_cffi import requests

BASE = Path(__file__).resolve().parent.parent.parent

vea_state = json.loads((BASE / "VEA" / "vea_session.json").read_text(encoding="utf-8"))
vea_cookies = [c for c in vea_state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
VEA_H = {
    "Accept": "*/*", "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/", "Origin": "https://www.vea.com.ar",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Cookie": "; ".join(f"{c['name']}={c['value']}" for c in vea_cookies),
}
JUM_H = {
    "Accept": "*/*", "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/", "Origin": "https://www.jumbo.com.ar",
}


def todos_los_skus(archivo, campo):
    out = []
    with open(archivo, encoding="utf-8") as f:
        for linea in f:
            o = json.loads(linea)
            if not o.get("available"):
                continue
            v = str(o.get(campo) or "").strip()
            if v.isdigit():
                out.append(v)
    return list(dict.fromkeys(out))


def contar_promos(r):
    try:
        return len((r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {})
    except Exception:
        return -1


if __name__ == "__main__":
    skus_vea = todos_los_skus(BASE / "VEA" / "vea_catalogo_v4.jsonl", "item_id")
    skus_jum = todos_los_skus(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", "sku")
    print(f"VEA: {len(skus_vea)} SKUs | Jumbo: {len(skus_jum)} SKUs\n")

    print("=== VEA: tamano de lote ===")
    for n in (200, 500, 1000, 2000, 5000, 8000):
        lote = skus_vea[:n]
        t0 = time.time()
        r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                          json={"seller": "jumboargentinav171sarmientoyalen", "skus": lote},
                          impersonate="chrome", headers=VEA_H, timeout=120)
        print(f"  {n:>5} SKUs -> {time.time()-t0:5.2f}s status={r.status_code} "
              f"bytes={len(r.content):>8} promos={contar_promos(r)}")

    print("\n=== Jumbo: tamano de lote ===")
    for n in (200, 500, 1000, 2000, 5000, 8000):
        lote = skus_jum[:n]
        t0 = time.time()
        r = requests.post("https://www.jumbo.com.ar/_v/search-promotions",
                          json={"seller": "jumboargentinaj5202martinez", "skus": lote},
                          impersonate="chrome", headers=JUM_H, timeout=120)
        print(f"  {n:>5} SKUs -> {time.time()-t0:5.2f}s status={r.status_code} "
              f"bytes={len(r.content):>8} promos={contar_promos(r)}")

    print("\n=== el 502 del comentario: seller equivocado? ===")
    for seller in ("jumboargentinaj5202martinez", "jumboargentinav171sarmientoyalen"):
        r = requests.post("https://www.jumbo.com.ar/_v/search-promotions",
                          json={"seller": seller, "skus": skus_jum[:40]},
                          impersonate="chrome", headers=JUM_H, timeout=60)
        print(f"  seller={seller:32} status={r.status_code} {r.text[:70]!r}")
