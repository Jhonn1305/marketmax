"""VEA_promotions.py - aplica descuentos reales via /_v/search-promotions.

Lee vea_catalogo_v4.jsonl (generado por VEA.py), consulta las promociones de los
item_id disponibles y agrega price_final:

    price_final = price_base * (1 - effectiveDiscount)

IMPORTANTE: `price` nunca se modifica; siempre es el precio de lista del
catalog_system. Asi el script es idempotente (correrlo N veces da lo mismo) y no
se acumulan descuentos.

RENDIMIENTO Y CONFIABILIDAD (medido 1/12/2026, tests/rendimiento/):
  - 4 hilos -> 3,5s contra 10,7s en serie. El resultado es IDENTICO: se comparo
    el dict completo (sku -> promo) en 2, 4 y 8 hilos y no falto ni una promo.
  - Tamano de lote: 2000 es el maximo (con 5000 el endpoint da 504).
  - REINTENTOS: antes un lote que fallaba se descartaba EN SILENCIO. En una
    corrida real se perdieron 2 lotes (1133 promos) sin que el script dijera
    nada. Ahora reintenta con espera creciente y avisa si igual falla.
  - `curl_cffi` ya NO es obligatorio: urllib devuelve exactamente el mismo JSON.
    Se mantiene curl_cffi igual, porque es una dependencia que ya esta instalada
    y funciona; no hay motivo para tocar lo que anda.
"""
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from curl_cffi import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Vive en VEA\, pero los datos y el config estan en la raiz del proyecto
# (igual que VEA.py). Si se calcula solo con .parent, busca VEA\VEA\.
BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

SELLER = "jumboargentinav171sarmientoyalen"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
URL = "https://www.vea.com.ar/_v/search-promotions"
BATCH = 2000        # maximo real: con 5000 el endpoint responde 504
HILOS = 4           # medido: 4 hilos, resultado identico al secuencial
ESPERAS = (2, 5, 10)

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/",
    "Origin": "https://www.vea.com.ar",
    "User-Agent": UA,
    "Cookie": cookie_header,
}

_lock = threading.Lock()
_fallidos = []      # lotes que no se pudieron bajar ni reintentando


def get_promos(skus, intento=0):
    """Promos de un lote. Reintenta ante 429/5xx y ante errores de red."""
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": skus},
                          impersonate="chrome", headers=H, timeout=90)
    except Exception as e:
        if intento < len(ESPERAS):
            time.sleep(ESPERAS[intento])
            return get_promos(skus, intento + 1)
        with _lock:
            print(f"  [ERROR] lote de {len(skus)}: {type(e).__name__}: {str(e)[:70]}")
        return {}

    if r.status_code == 200:
        try:
            return (r.json() or {}).get("promotions", {}).get("generic", {}).get("promotions", {}) or {}
        except ValueError:
            return {}

    # 504/502/429 son pasajeros: reintentar suele alcanzar.
    if r.status_code in (413, 429, 500, 502, 503, 504):
        if intento < len(ESPERAS):
            time.sleep(ESPERAS[intento])
            return get_promos(skus, intento + 1)
        # Ultimo recurso: partir el lote al medio antes de darlo por perdido.
        if len(skus) > 100:
            mid = len(skus) // 2
            with _lock:
                print(f"  HTTP {r.status_code}: partiendo {len(skus)} en {mid}+{len(skus)-mid}")
            return {**get_promos(skus[:mid]), **get_promos(skus[mid:])}
        with _lock:
            print(f"  [PERDIDO] lote de {len(skus)}: HTTP {r.status_code} {r.text[:80]}")
            _fallidos.append(len(skus))
        return {}

    with _lock:
        print(f"  [PERDIDO] HTTP {r.status_code}: {r.text[:100]}")
        _fallidos.append(len(skus))
    return {}


def main():
    productos = []
    with open(JSONL_FILE, encoding="utf-8") as f:
        for line in f:
            productos.append(json.loads(line))

    ids = [str(p["item_id"]) for p in productos if p.get("available") and p.get("item_id")]
    print(f"SKUs a consultar: {len(ids)}")

    lotes = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    promos = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=HILOS) as ex:
        for d in ex.map(get_promos, lotes):
            promos.update(d)
    print(f"  {len(lotes)} lotes en {time.time() - t0:.1f}s | promos={len(promos)}")

    aplicados = 0
    for p in productos:
        base = p.get("price")
        p.pop("price_final", None)
        p["discount"] = None
        p["promo_name"] = None

        if base is None:
            continue

        promo = promos.get(str(p.get("item_id"))) if p.get("available") and p.get("item_id") else None
        eff = None
        if promo and promo.get("effectiveDiscount"):
            try:
                eff = float(promo["effectiveDiscount"])
            except (TypeError, ValueError):
                eff = None

        # Descuentos fuera de (0, 1) son datos basura: dejamos el precio de lista.
        if eff is not None and 0 < eff < 1:
            p["price_final"] = round(base * (1 - eff), 2)
            p["discount"] = f"-{int(round(eff * 100))}%"
            p["promo_name"] = promo.get("name")
            aplicados += 1
        else:
            p["price_final"] = base

    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    JSONL_TMP.replace(JSONL_FILE)
    print(f"Aplicados {aplicados} descuentos de {len(ids)} SKUs.")
    if _fallidos:
        print(f"[AVISO] {len(_fallidos)} lotes se perdieron ({sum(_fallidos)} SKUs "
              f"sin consultar): esos productos quedan sin descuento.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
