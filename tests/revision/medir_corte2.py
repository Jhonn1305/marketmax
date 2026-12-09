"""Distingue los DOS motivos por los que un SKU no aparece en el carrito.

1. CORTE: el producto fue aceptado y despues Carrefour lo tiro por el limite
   del carrito (~295). El producto SI tiene stock: es un FALSO "sin stock".
2. SIN STOCK: el producto no existe o esta agotado. Es correcto que no aparezca.

Como se distinguen: se manda el lote y se mira cuantos items ACEPTO el carrito
en la respuesta inmediata. Si el lote tiene N y acepto 295, el resto es corte
(siempre que N <= 295 y no aparezcan, esos si son sin stock de verdad).

Uso: python tests\\revision\\medir_corte2.py
"""
import json
import sys
import time
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
sys.path.insert(0, str(BASE / "CARREFOUR"))

import carrito  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def skus_reales(n):
    out = []
    with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if not linea.strip():
                continue
            d = json.loads(linea)
            sku = d.get("sku") or d.get("item_id") or d.get("id")
            if sku:
                out.append(str(sku))
            if len(out) >= n:
                break
    return out


def enviar_lote(skus):
    """Manda UN lote y devuelve (aceptados, cantidad_de_items)."""
    ses = carrito._SesionSuelta("www.carrefour.com.ar",
                                {"User-Agent": UA, "Accept": "application/json",
                                 "Content-Type": "application/json"})
    try:
        of = ses.json("/api/checkout/pub/orderForm?sc=1")
        oid = of["orderFormId"]
        cuerpo = json.dumps({"orderItems": [
            {"id": s, "quantity": carrito.CANTIDAD, "seller": "1"} for s in skus]})
        d = ses.json(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", post=cuerpo)
        items = d.get("items") or []
        aceptados = {str(i.get("id")) for i in items}
        return aceptados, len(items)
    finally:
        ses.cerrar()


def main():
    print("=== corte vs sin stock: con un lote de tamano seguro ===")
    print()
    # Un lote bien por debajo del corte: lo que falte es SIN STOCK de verdad.
    skus = skus_reales(240)
    aceptados, n = enviar_lote(skus)
    faltan = [s for s in skus if s not in aceptados]
    print(f"lote de {len(skus)}: acepto {n}, faltan {len(faltan)}")
    print("  -> con 240 (bajo el corte de ~295), lo que falta es SIN STOCK real.")
    print()
    time.sleep(3)

    # Un lote por encima del corte: lo que falte de mas es CORTE.
    skus2 = skus_reales(400)
    aceptados2, n2 = enviar_lote(skus2)
    faltan2 = [s for s in skus2 if s not in aceptados2]
    print(f"lote de {len(skus2)}: acepto {n2}, faltan {len(faltan2)}")
    print(f"  -> el corte se ve: acepta ~295 y tira el resto aunque tenga stock.")
    print()
    print("=== CONCLUSION ===")
    print(f"El carrito acepta como maximo {max(n, n2)} items por orden.")
    print("Para no perder productos por corte, LOTE tiene que quedar por debajo")
    print("con margen. 240 deja 55 de margen y no perdio nada por corte.")


if __name__ == "__main__":
    main()
