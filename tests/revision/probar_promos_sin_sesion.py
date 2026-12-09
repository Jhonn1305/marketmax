# -*- coding: utf-8 -*-
r"""¿El endpoint de promos de VEA funciona SIN vea_session.json?"""
import json
from pathlib import Path

from curl_cffi import requests

BASE = Path("D:/Escritorio/MARKETMAX")
SELLER = "jumboargentinav171sarmientoyalen"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
URL = "https://www.vea.com.ar/_v/search-promotions"

# SKUs reales del catalogo
skus = []
for linea in open(BASE / "VEA" / "vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("available") and d.get("item_id"):
        skus.append(str(d["item_id"]))
    if len(skus) >= 200:
        break
print(f"probando con {len(skus)} SKUs")


def probar(nombre, cookie_header):
    h = {
        "Accept": "*/*",
        "Accept-Language": "es-AR,es;q=0.9",
        "Content-Type": "application/json",
        "Referer": "https://www.vea.com.ar/",
        "Origin": "https://www.vea.com.ar",
        "User-Agent": UA,
    }
    if cookie_header:
        h["Cookie"] = cookie_header
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": skus},
                          impersonate="chrome", headers=h, timeout=90)
        print(f"   {nombre:28} HTTP {r.status_code} | {len(r.content):,} bytes")
        if r.status_code == 200:
            d = r.json()
            if isinstance(d, dict):
                print(f"      claves: {list(d.keys())[:5]} | promos: {len(d)}")
            elif isinstance(d, list):
                print(f"      lista con {len(d)} promos")
        return r.status_code
    except Exception as e:
        print(f"   {nombre:28} ERR {e}")
        return None


print()
print("=== SIN cookie (lo que tendria el runner) ===")
probar("sin cookie", "")

print()
print("=== CON la cookie local (lo que hace hoy) ===")
state = json.loads((BASE / "VEA" / "vea_session.json").read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
print(f"   cookies de vea.com.ar: {len(cookies)}")
probar("con cookie local", header)

print()
print("=== solo el segmento de Mendoza ===")
cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
probar("con vtex_segment", "vtex_segment=" + cfg["vea_segment_cookie"])
