"""Sonda: el lote de 2000 falla a veces (504/timeout). Cuantas promos se pierden?

VEA secuencial con lotes de 2000 dio 643 promos; en paralelo 1776. El lote de
2000 es demasiado grande: a veces el servidor tarda >120s o corta con 504.

Se mide la tasa de exito real de lotes de 2000 vs 1000 vs 500, repitiendo
varias veces, y se ve cuantas promos devuelve cada tamano por SKU consultado.
"""
import json
import sys
import time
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


def post(lote, intento=0):
    t0 = time.time()
    try:
        r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                          json={"seller": "jumboargentina v171sarmientoyalen".replace(" ", ""), "skus": lote},
                          impersonate="chrome", headers=VEA_H, timeout=60)
    except Exception as e:
        return time.time() - t0, f"EXC {type(e).__name__}", 0
    if r.status_code != 200:
        return time.time() - t0, str(r.status_code), 0
    try:
        d = (r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {}
    except Exception:
        return time.time() - t0, "json", 0
    return time.time() - t0, "200", len(d)


if __name__ == "__main__":
    skus = todos(BASE / "VEA" / "vea_catalogo_v4.jsonl", "item_id")
    print(f"{len(skus)} SKUs\n")

    for lote_tam in (500, 1000, 2000):
        lotes = [skus[i:i + lote_tam] for i in range(0, len(skus), lote_tam)]
        print(f"=== lotes de {lote_tam}: {len(lotes)} lotes ===")
        tot = 0
        problemas = {}
        t0 = time.time()
        for lt in lotes:
            dt, st, n = post(lt)
            tot += n
            if st != "200":
                problemas[st] = problemas.get(st, 0) + 1
            print(f"   {len(lt):>5}SKUs {dt:6.2f}s status={st:<6} promos={n}")
        print(f"  TOTAL promos={tot} en {time.time()-t0:.1f}s | problemas={problemas}\n")
