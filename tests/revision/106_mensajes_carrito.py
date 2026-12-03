"""Sonda 27: los mensajes por producto, clasificados.

`withoutStock` aparece en TODOS los carritos pero nunca se sabe de cual. Antes
de confiar en el carrito hay que saber:

  A) `itemQuantityNotAvailable` ¿trae el itemId? ¿o solo el nombre?
  B) un producto que PIDIO 2 y el carrito dejo en 2  -> seguro hay >= 2
  C) un producto que PIDIO 2 y el carrito dejo en 1  -> solo queda 1
  D) un producto que PIDIO 2 y no entro            -> sin stock
  E) ¿y si pido 999? En el tope de 300 productos, ¿pedir 999 sigue trayendo
     el precio correcto? (lo que necesitamos para leer el stock real)
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
CAT = "/api/catalog_system/pub/products/search?ft=%s&_from=0&_to=49&sc=1"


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
        return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:120]


def skus(palabra, n=100):
    out = []
    d = 0
    while len(out) < n and d < 300:
        st, b = pedir(f"/api/catalog_system/pub/products/search?ft={palabra}"
                      f"&_from={d}&_to={d+49}&sc=1")
        if st not in (200, 206):
            break
        for p in json.loads(b):
            for it in (p.get("items") or []):
                if it.get("itemId"):
                    out.append({"sku": str(it["itemId"]),
                                "nombre": p.get("productName"),
                                "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1")})
        d += 50
    return out[:n]


def con_carrito(lote, cant):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None, st, b
    o = json.loads(b).get("orderFormId")
    cuerpo = json.dumps({"orderItems": [
        {"id": x["sku"], "quantity": cant, "seller": x.get("seller", "1")} for x in lote]})
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST", cuerpo)
    if st2 != 200:
        return None, st2, b2
    return json.loads(b2), st2, ""


M = skus("leche") + skus("galleta")
print(f"material: {len(M)} productos")

print("\n" + "=" * 78)
print("A) ¿QUE TRAE CADA MENSAJE? (pedir 2 de cada uno)")
print("=" * 78)
d, st, err = con_carrito(M, 2)
if d is None:
    print(f"  FAIL: HTTP {st} {err}")
    raise SystemExit(1)
print(f"  items en carrito: {len(d.get('items') or [])} de {len(M)}")
for m in (d.get("messages") or [])[:6]:
    print(f"  --- code={m.get('code')}")
    print(f"      fields={json.dumps(m.get('fields'), ensure_ascii=False)[:160]}")
    print(f"      text  ={str(m.get('text'))[:110]}")
codes = {}
for m in d.get("messages") or []:
    codes.setdefault(str(m.get("code")), []).append(m)
print(f"\n  codigos: { {k: len(v) for k, v in codes.items()} }")

print("\n" + "=" * 78)
print("B) LOS QUE PEDIDOS 2 ENTRARON CON 2 / CON 1 / NO ENTRARON")
print("=" * 78)
dent = {str(i.get("id")): i.get("quantity") for i in d.get("items") or []}
grupos = {"2": [], "1": [], "0": []}
for x in M:
    q = dent.get(x["sku"], 0)
    grupos["2" if q >= 2 else ("1" if q == 1 else "0")].append(x)
for k in ("2", "1", "0"):
    print(f"  entraron con {k}: {len(grupos[k])}")
    for x in grupos[k][:3]:
        print(f"      {x['nombre'][:55]}")

print("\n" + "=" * 78)
print("C) PEDIR 999: ¿cuantos entran y a que precio? (10 productos)")
print("=" * 78)
lote = M[:10]
d2, st, err = con_carrito(lote, 999)
if d2 is None:
    print(f"  FAIL: HTTP {st}")
else:
    for it in d2.get("items") or []:
        q = it.get("quantity") or 0
        val = it.get("value") or 0
        print(f"  sku {str(it.get('id')):<8} qty {q:>4}  value {val/100:>12,.2f}  "
              f"precio {val/q/100 if q else 0:>10,.2f}  lista {it.get('listPrice', 0)/100:>10,.2f}")
    print(f"  mensajes: {sorted({str(m.get('code')) for m in d2.get('messages') or []})}")

print("\n" + "=" * 78)
print("D) UN SOLO PRODUCTO, 999 UNIDADES VS 2 UNIDADES: ¿mismo precio unitario?")
print("=" * 78)
for x in M[:5]:
    d3, _, _ = con_carrito([x], 999)
    d4, _, _ = con_carrito([x], 2)
    def pu(dd):
        for i in (dd or {}).get("items") or []:
            q = i.get("quantity") or 0
            return (q, (i.get("value") or 0) / q / 100 if q else None)
        return (0, None)
    q3, p3 = pu(d3)
    q4, p4 = pu(d4)
    marca = "" if (p3 and p4 and abs(p3 - p4) < 0.01) else "   <<< DIFIERE"
    print(f"  {x['nombre'][:38]:<38} 999->{q3:>4}u {p3 and f'{p3:>10,.2f}'}  "
          f"2->{q4:>4}u {p4 and f'{p4:>10,.2f}'}{marca}")
