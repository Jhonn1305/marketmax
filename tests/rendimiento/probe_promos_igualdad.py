"""Sonda: paralelo vs secuencial devuelven EXACTAMENTE las mismas promos?

Esto es lo que decide si se puede reemplazar el original. Se compara el dict
completo (sku -> promo), no solo el conteo.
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


def pedir_vea(lote, reintentos=3):
    for intento in range(reintentos):
        try:
            r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                              json={"seller": "jumboargentinav171sarmientoyalen", "skus": lote},
                              impersonate="chrome", headers=VEA_H, timeout=90)
            if r.status_code == 200:
                return (r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {}
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep([2, 5, 10][intento])
                continue
            return {}
        except Exception:
            time.sleep([2, 5, 10][intento])
    return {}


def pedir_jum(lote, reintentos=3):
    out = {}
    for intento in range(reintentos):
        try:
            r = requests.post("https://www.jumbo.com.ar/_v/search-promotions",
                              json={"seller": "jumboargentinaj5202martinez", "skus": lote},
                              impersonate="chrome", headers=JUM_H, timeout=90)
            if r.status_code == 200:
                grupos = (r.json() or {}).get("promotions", {}) or {}
                for canal in ("generic", "sgc", "jumbo_prime"):
                    out.update((grupos.get(canal) or {}).get("promotions", {}) or {})
                return out
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep([2, 5, 10][intento])
                continue
            return {}
        except Exception:
            time.sleep([2, 5, 10][intento])
    return {}


def correr(fn, skus, lote, hilos):
    lotes = [skus[i:i + lote] for i in range(0, len(skus), lote)]
    comb = {}
    with ThreadPoolExecutor(max_workers=hilos) as ex:
        for d in ex.map(fn, lotes):
            comb.update(d)
    return comb


if __name__ == "__main__":
    for nombre, fn, arch, campo, lote in (
            ("VEA", pedir_vea, BASE / "VEA" / "vea_catalogo_v4.jsonl", "item_id", 2000),
            ("Jumbo", pedir_jum, BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", "sku", 500)):
        skus = todos(arch, campo)
        print(f"=== {nombre}: {len(skus)} SKUs ===")

        t0 = time.time()
        seq = correr(fn, skus, lote, 1)
        t_seq = time.time() - t0
        print(f"  secuencial (1 hilo): {t_seq:6.2f}s  promos={len(seq)}")

        for hilos in (2, 4, 8):
            t0 = time.time()
            par = correr(fn, skus, lote, hilos)
            t_par = time.time() - t0
            faltan = set(seq) - set(par)
            sobran = set(par) - set(seq)
            distintos = [k for k in set(seq) & set(par) if seq[k] != par[k]]
            ok = "IGUAL" if not faltan and not sobran and not distintos else "DISTINTO"
            print(f"  {hilos} hilos: {t_par:6.2f}s promos={len(par)} -> {ok}"
                  f" (faltan={len(faltan)} sobran={len(sobran)} distintos={len(distintos)})")
            if faltan:
                print("     faltan ej:", list(faltan)[:5])
        print()
