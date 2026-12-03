"""Sonda 28: precio unitario desde el carrito - la estructura cruda.

La sonda anterior devolvio `value = 0` en todas las lineas. Puede ser:
  (a) el carrito real no calcula `value` (el total esta en `totalizers`),
  (b) hay que usar `sellingPrice * quantity - discount`,
  (c) `value` solo aparece con la sesion del navegador (region/pickup).

Esta sonda imprime el JSON COMPLETO de una sola linea de carrito para ver
exactamente que campos hay, y lo compara con la web.
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"

NESTLE = ("52054", "https://www.carrefour.com.ar/"
          "nestle-chocolate-con-mani-90-grs-679742/p")


def pedir(ruta, metodo="GET", cuerpo=None, timeout=60):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:200]


def linea(sku, cant, sc=1, cp=None):
    st, b = pedir(f"/api/checkout/pub/orderForm?sc={sc}")
    if st != 200:
        return f"crear HTTP {st}"
    o = json.loads(b).get("orderFormId")
    if cp:
        pedir(f"/api/checkout/pub/orderForm/{o}/shippingData?sc={sc}", "POST",
              json.dumps({"logisticsInfo": [], "selectedAddresses": [{
                  "addressType": "residential", "postalCode": cp,
                  "country": "ARG"}]}))
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc={sc}", "POST",
                    json.dumps({"orderItems": [
                        {"id": sku, "quantity": cant, "seller": "1"}]}))
    if st2 != 200:
        return f"agregar HTTP {st2} {b2[:200]}"
    return json.loads(b2)


print("=" * 78)
print("1) LINEA CRUDA: 2 unidades del Nestle, sin sucursal (sc=1)")
print("=" * 78)
d = linea(NESTLE[0], 2)
if isinstance(d, str):
    print(d)
else:
    it = (d.get("items") or [{}])
    print(json.dumps(it, ensure_ascii=False, indent=1)[:3000])
    print("\n  TOTALIZERS:", json.dumps(d.get("totalizers"), ensure_ascii=False))
    print("  value:", d.get("value"), " itemsValue:", d.get("itemsValue"))
    print("  messages:", [(m.get("code"), str(m.get("text"))[:50])
                          for m in (d.get("messages") or [])[:3]])

print("\n" + "=" * 78)
print("2) CON SUCURSAL DE MENDOZA (CP 5501)")
print("=" * 78)
d2 = linea(NESTLE[0], 2, cp="5501")
if isinstance(d2, str):
    print(d2)
else:
    it = (d2.get("items") or [{}])
    print(json.dumps(it, ensure_ascii=False, indent=1)[:2500])
    print("\n  value:", d2.get("value"))
    print("  logisticsInfo:", json.dumps(
        (d2.get("shippingData") or {}).get("logisticsInfo") or [], ensure_ascii=False)[:800])
