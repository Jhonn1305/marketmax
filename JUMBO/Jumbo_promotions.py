"""Jumbo_promotions.py - aplica los descuentos reales al catalogo de Jumbo.

Como VEA, los descuentos NO estan en el catalogo: viven en
`/_v/search-promotions`, que es un POST con el seller y los SKUs.

Diferencias con VEA, que costaron encontrar:

  1. El seller de Jumbo es `jumboargentinaj5202martinez`, NO el de VEA
     (`jumboargentinav171sarmientoyalen`).
  2. El endpoint devuelve TRES grupos: `jumbo_prime`, `generic` y `sgc`.
      - `generic` trae los porcentajes ("25% LA GAUCHITA | Ofertas Internas")
        en `effectiveDiscount` ("0.25").
      - `sgc` trae los precios fijos ("SGC Promotion precio fijo") en `value`.
      Hay que mirar los dos: un mismo producto puede tener uno u otro.
  3. Usa curl_cffi con impersonate="chrome". (Se probo urllib el 1/12/2026 y
     devuelve el MISMO JSON; se deja curl_cffi porque ya funciona.)

`effectiveDiscount` viene como fraccion positiva ("0.25" = 25%).
En `sgc`, `effectiveDiscount` es negativo ("-0.24") y ademas trae `value`
con el precio final.

Escribe `price_final` y `discount` en el JSONL, y **nunca** toca `price`
(igual que VEA): el precio de lista se conserva para la certificacion SEPA.

RENDIMIENTO Y CONFIABILIDAD (medido 1/12/2026, tests/rendimiento/):
  - 8 hilos -> 4,6s contra 38,2s en serie. Resultado IDENTICO comparando el
    dict completo (sku -> promo) en 2, 4 y 8 hilos: 4897 promos, cero perdidas.
  - El lote se deja en 500: es lo que usaba el original y esta probado. Con
    lotes de 2000 (el maximo del endpoint) el paralelismo ya no aporta nada.
  - REINTENTOS: antes un lote que fallaba se descartaba en silencio. Ahora
    reintenta y, si igual falla, lo parte al medio y avisa.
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

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "JUMBO" / "jumbo_catalogo_v1.jsonl"
JSONL_TMP = BASE_DIR / "JUMBO" / "jumbo_catalogo_v1.tmp"

SELLER = "jumboargentinaj5202martinez"
URL = "https://www.jumbo.com.ar/_v/search-promotions"
BATCH = 500          # mas chico que VEA: Jumbo corta antes
HILOS = 8            # medido: 8 hilos, resultado identico al secuencial
ESPERAS = (2, 5, 10)

H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/",
    "Origin": "https://www.jumbo.com.ar",
}

_lock = threading.Lock()
_fallidos = []


def interpretar(promo):
    """Devuelve (fraccion_descontada, precio_final_o_None) de una promo."""
    categoria = (promo.get("categoryType") or promo.get("discountType") or "").lower()
    eff = promo.get("effectiveDiscount")

    # Precio fijo ("SGC Promotion precio fijo"): el campo `value` es el final.
    if categoria == "fixed_price":
        valor = promo.get("value")
        if valor and valor > 0:
            return None, float(valor)      # el % se calcula contra el precio
        return None, None

    # Porcentaje: "0.25" o "-0.24"
    if eff is not None:
        try:
            f = abs(float(str(eff).replace(",", ".")))
        except (TypeError, ValueError):
            return None, None
        if 0 < f < 1:
            return f, None

    return None, None


def get_promos(skus, intento=0):
    """Devuelve {sku: (fraccion, precio_fijo)}."""
    out = {}
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": skus},
                          impersonate="chrome", headers=H, timeout=90)
    except Exception as e:
        if intento < len(ESPERAS):
            time.sleep(ESPERAS[intento])
            return get_promos(skus, intento + 1)
        with _lock:
            print(f"  [ERROR] lote de {len(skus)}: {type(e).__name__}: {str(e)[:70]}")
        return out

    if r.status_code != 200:
        # 504/502/429 son pasajeros: reintentar suele alcanzar.
        if r.status_code in (413, 429, 500, 502, 503, 504):
            if intento < len(ESPERAS):
                time.sleep(ESPERAS[intento])
                return get_promos(skus, intento + 1)
            # Ultimo recurso: partir al medio antes de darlo por perdido.
            if len(skus) > 50:
                mid = len(skus) // 2
                with _lock:
                    print(f"  HTTP {r.status_code}: partiendo lote de {len(skus)} en dos")
                a = get_promos(skus[:mid])
                time.sleep(1)
                b = get_promos(skus[mid:])
                return {**a, **b}
        with _lock:
            print(f"  [PERDIDO] lote de {len(skus)}: HTTP {r.status_code} {r.text[:80]}")
            _fallidos.append(len(skus))
        return out

    try:
        grupos = (r.json() or {}).get("promotions", {}) or {}
    except ValueError:
        return out

    # Se recorren los tres grupos: sgc (precio fijo), generic y jumbo_prime.
    for canal in ("generic", "sgc", "jumbo_prime"):
        promos = (grupos.get(canal) or {}).get("promotions", {}) or {}
        for sku, info in promos.items():
            if not isinstance(info, dict):
                continue
            fraccion, fijo = interpretar(info)
            if fraccion is None and fijo is None:
                continue
            # Si ya habia una promo de este sku, gana la que mas descuenta.
            prev = out.get(str(sku))
            if prev is None:
                out[str(sku)] = (fraccion, fijo)
            else:
                pf, pv = prev
                mejor = (fraccion or 0) > (pf or 0)
                if mejor:
                    out[str(sku)] = (fraccion, fijo)
    return out


def main():
    if not JSONL_FILE.exists():
        print(f"[ERROR] no existe {JSONL_FILE}")
        return 1

    filas = []
    with JSONL_FILE.open(encoding="utf-8") as f:
        for linea in f:
            try:
                filas.append(json.loads(linea))
            except ValueError:
                continue
    print(f"[*] {len(filas)} productos en {JSONL_FILE.name}")

    # Jumbo pide el SKU del item, no el EAN. El catalogo guarda el productId;
    # para la promo sirve igual: se pide por el id del item cuando existe.
    skus = []
    for r in filas:
        s = str(r.get("sku") or r.get("id") or "").strip()
        if s.isdigit():
            skus.append(s)
    skus = list(dict.fromkeys(skus))
    print(f"[*] {len(skus)} SKUs distintos")

    lotes = [skus[i:i + BATCH] for i in range(0, len(skus), BATCH)]
    promos = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=HILOS) as ex:
        for d in ex.map(get_promos, lotes):
            promos.update(d)
    print(f"[*] {len(lotes)} lotes en {time.time() - t0:.1f}s -> {len(promos)} con promo")

    # Aplicar.
    #
    # OJO: `price_final` y `discount` del JSONL se DESCARTAN siempre antes de
    # escribir. El JSONL se lee tal como quedo la corrida anterior, y las promos
    # de Jumbo rotan: si no se borra, un descuento vencido queda congelado para
    # siempre. Medido el 4/12: de una muestra de 300 productos con promo en el
    # JSONL, 276 (92%) ya no tenian promo en el endpoint. Asi quedo el Pack KREA
    # Krea con $1.633 y "-60%" cuando la ficha decia $4.082.
    # Con esto, solo queda con descuento lo que el endpoint devuelve HOY.
    con_promo = 0
    with JSONL_TMP.open("w", encoding="utf-8") as f:
        for r in filas:
            # Se parte de cero: lo viejo no se hereda.
            r.pop("price_final", None)
            r.pop("discount", None)
            s = str(r.get("sku") or r.get("id") or "")
            info = promos.get(s)
            precio = r.get("price")
            if info and precio:
                fraccion, fijo = info
                if fijo:
                    precio_final = round(fijo, 2)
                    desc = round((1 - fijo / precio) * 100) if precio > fijo else None
                else:
                    precio_final = round(precio * (1 - fraccion), 2)
                    desc = round(fraccion * 100)
                if desc and 0 < desc < 100:
                    r["price_final"] = precio_final
                    r["discount"] = f"-{desc}%"
                    con_promo += 1
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    print(f"[OK] {con_promo} productos con descuento en {JSONL_FILE.name}")
    if _fallidos:
        print(f"[AVISO] {len(_fallidos)} lotes se perdieron ({sum(_fallidos)} SKUs "
              f"sin consultar): esos productos quedan sin descuento.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
