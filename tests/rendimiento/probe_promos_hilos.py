"""Sonda: concurrencia en /_v/search-promotions.

Hoy todo es secuencial con sleep(0.2)/sleep(0.3) entre lotes.
Se mide cuantos POST simultaneos aguanta cada super sin errores, y si el
resultado combinado es identico al secuencial (clave: no perder promos).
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
    "Accept": "*/*", "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/", "Origin": "https://www.vea.com.ar",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Cookie": "; ".join(f"{c['name']}={c['value']}" for c in vea_cookies),
}
JUM_H = {
    "Accept": "*/*", "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/", "Origin": "https://www.jumbo.com.ar",
}


def todos(archivo, campo):
    out = []
    with open(archivo, encoding="utf-8") as f:
        for linea in f:
            o = json.loads(linea)
            if o.get("available"):
                v = str(o.get(campo) or "").strip()
                if v.isdigit():
                    out.append(v)
    return list(dict.fromkeys(out))


def promos_vea(skus):
    r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                      json={"seller": "jumboargentinav171sarmientoyalen", "skus": skus},
                      impersonate="chrome", headers=VEA_H, timeout=120)
    if r.status_code != 200:
        return None
    return (r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {}


def promos_jum(skus):
    r = requests.post("https://www.jumbo.com.ar/_v/search-promotions",
                      json={"seller": "jumboargentinaj5202martinez", "skus": skus},
                      impersonate="chrome", headers=JUM_H, timeout=120)
    if r.status_code != 200:
        return None
    return (r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {}


def correr(fn, skus, lote, hilos, pausa=0.0):
    lotes = [skus[i:i + lote] for i in range(0, len(skus), lote)]
    t0 = time.time()
    fallos = 0
    comb = {}
    if hilos == 1:
        for lt in lotes:
            d = fn(lt)
            if d is None:
                fallos += 1
            else:
                comb.update(d)
            if pausa:
                time.sleep(pausa)
    else:
        with ThreadPoolExecutor(max_workers=hilos) as ex:
            for d in ex.map(fn, lotes):
                if d is None:
                    fallos += 1
                else:
                    comb.update(d)
    return time.time() - t0, len(comb), fallos


if __name__ == "__main__":
    skus_vea = todos(BASE / "VEA" / "vea_catalogo_v4.jsonl", "item_id")
    skus_jum = todos(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", "sku")

    for nombre, fn, skus, lote_actual in (
            ("VEA", promos_vea, skus_vea, 2000),
            ("Jumbo", promos_jum, skus_jum, 2000)):
        print(f"=== {nombre}: {len(skus)} SKUs, lotes de {lote_actual} ===")
        base = None
        for hilos in (1, 2, 4, 8):
            dt, n, fallos = correr(fn, skus, lote_actual, hilos)
            if base is None:
                base = n
            flag = "" if n == base else f"  <-- PERDIO {base - n} promos"
            print(f"  hilos={hilos:<3} {dt:6.2f}s promos={n:<5} fallos={fallos}{flag}")
        print()
