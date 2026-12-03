"""Sonda 51: las dos que se escaparon del filtro, con la ficha abierta.

Quedan mal despues del filtro de desplome:
    Sidra Dada 750 ml          API 10.500   carrito  4.405,55  ficha 6.825
    Limpiafondo premium 5 pos  API 25.900   carrito  1.900      ficha ?

Las dos traen `priceTag`, asi que el filtro las deja pasar. Para cerrarlas hay
que entender de donde sale el numero.

Se miran las dos lineas del carrito ENTERAS: priceTags (nombre, valor,
porcentaje), priceDefinition.sellingPrices, y el catalogo crudo (Price,
ListPrice, teasers).

La pregunta: ¿el carrito aplica el descuento MAS DE UNA VEZ?
    Sidra: 10.500 * 0,65 = 6.825   (una vez)
           4.405,55 = 6.825 * 0,645  (otra vez, otro 35%)
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"

OBJETIVO = ["Sidra Dad", "Limpiafondo"]


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
casos = [f for f in filas if any(o in (f.get("name") or "") for o in OBJETIVO)]
print(f"encontrados: {[(c['name'], c['sku']) for c in casos]}")

for c in casos:
    print("\n" + "=" * 78)
    print(f"{c['name']}   (JSONL: ${c['price']:,.2f})")
    print("=" * 78)

    # --- catalogo crudo ---
    st, b = pedir(f"/api/catalog_system/pub/products/search?fq=skuId:{c['sku']}&sc=1")
    if st in (200, 206) and b:
        for p in json.loads(b):
            for it in p.get("items") or []:
                if str(it.get("itemId")) != str(c["sku"]):
                    continue
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    print(f"  CATALOGO: Price {co.get('Price'):>12,.2f}  "
                          f"List {co.get('ListPrice'):>12,.2f}  "
                          f"Av {co.get('IsAvailable')}")
                    print(f"            teasers: "
                          f"{[t.get('Name') for t in (co.get('Teasers') or [])][:3]}")

    # --- carrito ---
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    o = json.loads(b)["orderFormId"]
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": c["sku"], "quantity": 50, "seller": "1"}]}))
    d = json.loads(b2)
    for it in d.get("items") or []:
        q = it.get("quantity") or 1
        print(f"  CARRITO : price {it.get('price')/100:>12,.2f}  "
              f"selling {it.get('sellingPrice')/100:>12,.2f}  qty {q}")
        print(f"            priceTags:")
        for t in it.get("priceTags") or []:
            print(f"              value={t.get('value'):>10} "
                  f"rawValue={t.get('rawValue')} "
                  f"pct={t.get('isPercentual')} "
                  f"name={str(t.get('name'))[-40:]}")
        pd = it.get("priceDefinition") or {}
        print(f"            priceDefinition: calc={pd.get('calculatedSellingPrice')} "
              f"total={pd.get('total')} sellingPrices={pd.get('sellingPrices')}")
    for m in (d.get("messages") or [])[:3]:
        print(f"  MSG {m.get('code')}: {str(m.get('text'))[:80]}")
    print(f"  LINK: {c.get('link')}")
