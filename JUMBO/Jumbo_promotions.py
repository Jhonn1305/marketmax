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
    """Devuelve (fraccion_descontada, precio_final_o_None) de una promo.

    Devuelve (None, None) cuando la promo NO cambia el precio de UNA unidad.
    """
    categoria = (promo.get("categoryType") or promo.get("discountType") or "").lower()
    eff = promo.get("effectiveDiscount")

    # CONDICIONALES: no cambian el precio de una unidad.
    #
    #   nxm       -> "4x3": el `effectiveDiscount` (0.25) es el promedio si te
    #                llevas 4, NO el precio de una unidad. Aplicarlo dejaba el
    #                Vaso Valencia a $5.092 con "-25%" cuando en góndola dice
    #                $6.790 y "4x3".
    #   buy_x_get_y / segunda unidad: idem.
    #
    # OJO: se devuelve (None, None) para NO tocar el precio, pero la promo NO
    # se pierde: `etiqueta_condicional()` la convierte en el texto "4x3" que la
    # pagina muestra al lado del precio y que el carrito aplica segun la
    # cantidad. El precio unitario queda en el de gondola.
    CONDICIONALES = {"nxm", "buy_x_get_y", "second_unit", "secondunit",
                     "percentual_2da", "bogo"}
    if categoria in CONDICIONALES:
        return None, None
    # El script suele decir "4x3" aunque categoryType venga vacio.
    if texto_condicional(promo.get("name") or "") or \
       texto_condicional(promo.get("code") or ""):
        return None, None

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


def etiqueta_condicional(promo):
    """Texto de la promo condicional para mostrar en la pagina: "4x3", "2x1".

    Devuelve None si la promo no es condicional. Esto es lo que se guarda en
    `discount` sin tocar `price_final`: la tabla muestra "$6.790 4x3" / "$5.092
    c/u 4x3" y el carrito lo aplica solo si se lleva la cantidad justa.
    """
    categoria = (promo.get("categoryType") or promo.get("discountType") or "").lower()
    # El campo `code` es el que trae el "4x3" limpio.
    for fuente in (promo.get("code"), promo.get("name")):
        m = re.search(r"\b(\d+)\s*[xX]\s*(\d+)\b", str(fuente or ""))
        if m:
            lleva, paga = int(m.group(1)), int(m.group(2))
            if 0 < paga < lleva:
                return f"{lleva}x{paga}"

    # "2DA UNIDAD AL 70%": el texto puede venir en name o en code.
    textos = " ".join(str(promo.get(k) or "")
                      for k in ("name", "code", "shortDescription"))
    es_segunda = (categoria in {"second_unit", "secondunit", "percentual_2da"}
                  or re.search(r"\b(2da|2do|segunda|segundo)\b", textos, re.I))
    if es_segunda:
        # El % puede venir en el texto o en effectiveDiscount.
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

    if categoria in {"nxm", "buy_x_get_y", "bogo"}:
        return "2x1"           # sin el dato explicito, el mas comun
    return None


def precio_con_promo(cantidad, precio_unit, etq):
    """Cuanto sale esa cantidad aplicando la promo condicional.

    4x3 con 12 unidades -> paga 9. Con 3 no aplica. Lo mismo que hace
    `evaluarPromo()` en la pagina, pero aca para poder verificarlo.
    """
    t = str(etq or "")
    m = re.match(r"^(\d+)\s*x\s*(\d+)$", t, re.I)
    if not m or not precio_unit:
        return None
    lleva, paga = int(m.group(1)), int(m.group(2))
    if lleva <= 0 or paga >= lleva or cantidad < lleva:
        return None
    grupos = cantidad // lleva
    resto = cantidad % lleva
    return (grupos * paga + resto) * precio_unit


def texto_condicional(txt):
    """True si el texto de la promo describe una condicion (4x3, 2da al 70%)."""
    t = str(txt or "")
    if re.search(r"\d+\s*x\s*\d+", t, re.I):
        return True
    if re.search(r"\b(2da|2do|segunda|segundo)\b", t, re.I):
        return True
    return False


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
    #
    # Cada entrada de `out` es (fraccion, precio_fijo, etiqueta_condicional):
    #   - Si es promo normal: (0.25, None, None) o (None, 14990.0, None).
    #   - Si es condicional:  (None, None, "4x3"). NO cambia el precio unitario,
    #     pero la etiqueta se guarda para que la pagina muestre "4x3" al lado
    #     del precio y el carrito lo aplique segun la cantidad.
    for canal in ("generic", "sgc", "jumbo_prime"):
        promos = (grupos.get(canal) or {}).get("promotions", {}) or {}
        for sku, info in promos.items():
            if not isinstance(info, dict):
                continue
            fraccion, fijo = interpretar(info)
            cond = None
            if fraccion is None and fijo is None:
                # No toca el precio. Puede ser una condicional: se guarda la
                # etiqueta sola, sin precio.
                cond = etiqueta_condicional(info)
                if not cond:
                    continue
            prev = out.get(str(sku))
            if prev is None:
                out[str(sku)] = (fraccion, fijo, cond)
                continue
            pf, pv, pc = prev
            # Prioridad: un descuento REAL (sobre el precio) gana sobre una
            # condicional, porque ya cambia lo que se paga por unidad.
            if fraccion is not None or fijo is not None:
                if pf is None and pv is None:
                    out[str(sku)] = (fraccion, fijo, None)
                elif (fraccion or 0) > (pf or 0):
                    out[str(sku)] = (fraccion, fijo, pc)
            elif pc is None:
                out[str(sku)] = (pf, pv, cond)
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
    condicional = 0
    with JSONL_TMP.open("w", encoding="utf-8") as f:
        for r in filas:
            # Se parte de cero: lo viejo no se hereda.
            r.pop("price_final", None)
            r.pop("discount", None)
            s = str(r.get("sku") or r.get("id") or "")
            info = promos.get(s)
            precio = r.get("price")
            if info and precio:
                fraccion, fijo, cond = info
                if cond:
                    # CONDICIONAL (4x3, 2x1, 2da unidad): el precio unitario NO
                    # cambia. Se deja `price_final` sin tocar (se guarda el de
                    # gondola) y se pone la etiqueta en `discount`. La pagina
                    # muestra "4x3" al lado del precio y el carrito lo aplica
                    # solo si se lleva la cantidad justa.
                    r["discount"] = cond
                    condicional += 1
                else:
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
    print(f"[OK] {con_promo} productos con descuento directo en {JSONL_FILE.name}")
    print(f"[OK] {condicional} productos con promo condicional (4x3, 2da, 2x1)")
    if _fallidos:
        print(f"[AVISO] {len(_fallidos)} lotes se perdieron ({sum(_fallidos)} SKUs "
              f"sin consultar): esos productos quedan sin descuento.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
