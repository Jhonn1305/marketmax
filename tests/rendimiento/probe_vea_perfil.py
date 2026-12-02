"""Perfila de donde salen los 286s de VEA.

Sospecha: `_paginas` descarga todas las paginas de cada hoja de a UNA hoja por
vez (bloqueante). Hay ~150 hojas; si cada una tarda ~1.2s en su primera pagina
y el resto en paralelo, se van 180s solo en latencia de arranque.
"""
import json
import sys
import time
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
SYS_WORKERS = 32
from http_rapido import Sesion  # noqa: E402

CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_segment={SEG}"}
CS = "/api/catalog_system/pub/products/search"


def url(fqs, d=0, h=4):
    p = [f"_from={d}", f"_to={h}", f"sc={SC}",
         "regionId=" + urllib.parse.quote(REGION, safe="")]
    p += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    return CS + "?" + "&".join(p)


if __name__ == "__main__":
    ses = Sesion("www.vea.com.ar", headers=H, timeout=60)
    try:
        print("=== latencia de una sonda (pagina de 5) ===")
        for k in range(5):
            t0 = time.time()
            ses.total(url(["C:/1/", "P:[1 TO 100000000]"]))
            print(f"  sonda {k}: {time.time() - t0:.2f}s")

        print("=== latencia de una pagina llena (50) ===")
        for k in range(5):
            t0 = time.time()
            ses.json(url(["C:/1/", "P:[1 TO 100000000]"], 0, 49))
            print(f"  pagina 50 {k}: {time.time() - t0:.2f}s")

        print("=== cuantas paginas hacen falta en total ===")
        t = ses.total(url(["C:/1/", "P:[1 TO 100000000]"]))
        print(f"  Almacen con precio: {t} -> {t // 50 + 1} paginas")
    finally:
        ses.cerrar()
