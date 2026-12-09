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
import re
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

state = {}
if SESSION_FILE.exists():
    state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
else:
    # Medido el 9/12: el endpoint responde IDENTICO sin sesion (mismos 23.760
    # bytes con 200 SKUs). La sesion solo aporta cookies de navegador que no
    # cambian nada. Antes esto reventaba con FileNotFoundError y la etapa de
    # promociones fallaba entera en GitHub Actions, donde no hay sesion.
    print("[AVISO] sin vea_session.json: se piden las promociones sin cookies")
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


def etiqueta_condicional(promo):
    """Texto de la promo condicional: "3x2", "2x1", "70% 2da". None si no lo es.

    Mismo criterio que Jumbo_promotions.py. El campo `code` trae el texto limpio
    ("3x2"); si viene vacio se busca en `name`.
    """
    if not promo:
        return None
    cat = (promo.get("categoryType") or promo.get("discountType") or "").lower()

    for fuente in (promo.get("code"), promo.get("name")):
        m = re.search(r"\b(\d+)\s*[xX]\s*(\d+)\b", str(fuente or ""))
        if m:
            lleva, paga = int(m.group(1)), int(m.group(2))
            if 0 < paga < lleva:
                return f"{lleva}x{paga}"

    textos = " ".join(str(promo.get(k) or "")
                      for k in ("name", "code", "shortDescription"))
    es_segunda = (cat in {"second_unit", "secondunit", "percentual_2da"}
                  or re.search(r"\b(2da|2do|segunda|segundo)\b", textos, re.I))
    if es_segunda:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", textos)
        pct = None
        if m:
            pct = float(m.group(1).replace(",", "."))
        else:
            try:
                pct = abs(float(str(promo.get("effectiveDiscount")).replace(",", "."))) * 100
            except (TypeError, ValueError):
                pct = None
        if pct and 0 < pct < 100:
            return f"{int(round(pct))}% 2da"
        return "2da"

    if cat in {"nxm", "buy_x_get_y", "bogo"}:
        return "2x1"
    return None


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
    condicionales = 0
    for p in productos:
        base = p.get("price")
        p.pop("price_final", None)
        p["discount"] = None
        p["promo_name"] = None

        if base is None:
            continue

        promo = promos.get(str(p.get("item_id"))) if p.get("available") and p.get("item_id") else None

        # TRES TIPOS DE PROMO, y hay que tratarlas distinto:
        #
        #   fixed_price  -> `value` ES el precio final, exacto ($14.990). El
        #                   `effectiveDiscount` es un redondeo (0.61) que NO
        #                   coincide: 37990 * (1 - 0.61) = 14.816, no 14.990.
        #   nxm (3x2, 2x1) -> CONDICIONAL. `effectiveDiscount` (0.33) es el
        #                   promedio SI te llevas 3, no el precio de una
        #                   unidad. La gondola dice $1.490 y "3x2".
        #   porcentaje   -> `effectiveDiscount` es la fraccion real.
        #
        # Antes se usaba `effectiveDiscount` siempre. Con la camisa URB daba
        # $17.095 en vez de $14.990 (la web mostraba -61%, la base -55%).
        # Medido el 7/12: de 570 promos de precio fijo, 525 quedaban mal.
        # Y con los 3x2 pasaba lo mismo: los Caramelos Mogul daban $998 (33%)
        # cuando la gondola dice $1.490 y "3x2".
        cat = (promo.get("categoryType") or promo.get("discountType") or "").lower() if promo else ""
        # Las condicionales se detectan por tipo o por el texto ("3x2"/"2da").
        cond = etiqueta_condicional(promo) if promo else None
        fijo = None
        eff = None
        if promo:
            if cat == "fixed_price":
                valor = promo.get("value")
                try:
                    v = float(valor)
                    if v > 0:
                        fijo = v
                except (TypeError, ValueError):
                    fijo = None
            if promo.get("effectiveDiscount") is not None:
                try:
                    eff = abs(float(str(promo["effectiveDiscount"]).replace(",", ".")))
                except (TypeError, ValueError):
                    eff = None

        if cond:
            # CONDICIONAL (3x2, 2x1, 2da unidad): el precio unitario NO cambia.
            # `price_final` se deja en None para que caiga al precio de gondola,
            # y la etiqueta va en `discount`. La pagina muestra "3x2" al lado
            # del precio y el carrito lo aplica solo si se lleva la cantidad.
            p["discount"] = cond
            p["promo_name"] = promo.get("name")
            condicionales += 1
        elif fijo is not None and fijo < base:
            # Precio fijo: manda el `value`. El % se calcula contra el precio.
            p["price_final"] = round(fijo, 2)
            p["discount"] = f"-{int(round((1 - fijo / base) * 100))}%"
            p["promo_name"] = promo.get("name")
            aplicados += 1
        elif eff is not None and 0 < eff < 1:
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
    print(f"[OK] {condicionales} productos con promo condicional (3x2, 2x1, 2da)")
    if _fallidos:
        print(f"[AVISO] {len(_fallidos)} lotes se perdieron ({sum(_fallidos)} SKUs "
              f"sin consultar): esos productos quedan sin descuento.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
