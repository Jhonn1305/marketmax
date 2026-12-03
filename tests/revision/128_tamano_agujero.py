"""Sonda 49: ¿cuanto abajo miente el carrito? Tamaño real del agujero.

El primer barrido con carrito dejo 3 precios falsos (Queso bocconcino $174 vs
$7.385 reales, Mantecol $2.490 vs $108.990, Abrelatas $1.490 vs $12.990).
Los tres tenian `IsAvailable: False` en el catalogo.

Hipotesis: el carrito devuelve un precio de LIQUIDACION para los productos
que el catalogo marca como no disponibles, y ese precio no es el que ve el
cliente en la ficha.

Se mide sobre TODO el catalogo (20.962 productos):
   1) cuantos tienen IsAvailable False y que les dio el carrito
   2) cuantos precios cambio el carrito y en que direccion
   3) cuantos bajaron mas de 2x / 5x / 10x
   4) en los que bajaron, que IsAvailable tenian
   5) muestra contra la ficha de los que bajaron mucho con IsAvailable True
"""
import json
import statistics
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
CAT = "/api/catalog_system/pub/products/search?_from=%d&_to=%d&sc=1"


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


print("=" * 78)
print("1) LEER EL CATALOGO CON IsAvailable")
print("=" * 78)
# El catalogo no pagina mas alla de 2.550 con search. Para cubrir todo se
# recorren las categorias de nivel 1, igual que hace el scraper, pero aca
# alcanza con la primera pagina de cada una + los rangos que ya conocemos.
# MEJOR: se lee el JSONL recien generado y se consulta la API por EAN.
filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
print(f"  JSONL: {len(filas)} productos (con el precio que puso el carrito)")

# El JSONL no guarda IsAvailable del catalogo (el carrito lo piso). Hay que
# reconsultarlo. Se usa el endpoint por EAN, que es exacto.
print("\n  reconsultando IsAvailable por EAN...")
import threading  # noqa: E402

api = {}
lock = threading.Lock()
cola = list(filas)
HILOS = 16


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        ean = f.get("ean")
        st, b = pedir(f"/api/catalog_system/pub/products/search"
                      f"?fq=alternateIds_Ean:{ean}&sc=1")
        if st not in (200, 206) or not b:
            continue
        try:
            d = json.loads(b)
        except ValueError:
            continue
        for p in d:
            for it in p.get("items") or []:
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    if (co.get("Price") or 0) <= 0:
                        continue
                    with lock:
                        api[ean] = {"price": float(co["Price"]),
                                    "avail": bool(co.get("IsAvailable")),
                                    "list": co.get("ListPrice"),
                                    "um": it.get("unitMultiplier") or 1}
                    break


hs = [threading.Thread(target=trab) for _ in range(HILOS)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"  API: {len(api)}/{len(filas)} con datos")

print("\n" + "=" * 78)
print("2) CUANTOS TIENEN IsAvailable FALSE")
print("=" * 78)
no_disp = [f for f in filas if f.get("ean") in api and not api[f["ean"]]["avail"]]
disp = [f for f in filas if f.get("ean") in api and api[f["ean"]]["avail"]]
print(f"  disponibles    : {len(disp)}")
print(f"  NO disponibles : {len(no_disp)}")

print("\n" + "=" * 78)
print("3) QUE HIZO EL CARRITO CON CADA GRUPO")
print("=" * 78)
for nombre, grupo in (("DISPONIBLES", disp), ("NO DISPONIBLES", no_disp)):
    igual = baja = sube = 0
    ratios_baja = []
    for f in grupo:
        a = api[f["ean"]]["price"]
        n = f.get("price") or 0
        if abs(n - a) < 0.02:
            igual += 1
        elif n < a:
            baja += 1
            ratios_baja.append(a / n)
        else:
            sube += 1
    print(f"\n  {nombre}: {len(grupo)}")
    print(f"    carrito == catalogo : {igual}")
    print(f"    carrito MAS BARATO  : {baja}")
    print(f"    carrito MAS CARO    : {sube}")
    if ratios_baja:
        ratios_baja.sort()
        print(f"    ratio cat/carrito   : mediana {statistics.median(ratios_baja):.2f} "
              f"max {ratios_baja[-1]:.1f}")
        for umbral in (2, 5, 10):
            cuantos = sum(1 for r in ratios_baja if r > umbral)
            print(f"      bajo mas de {umbral}x : {cuantos}")

print("\n" + "=" * 78)
print("4) LOS QUE BAJARON MUCHO Y AUN ASI EL CATALOGO DICE DISPONIBLE")
print("=" * 78)
sospechosos = []
for f in disp:
    a = api[f["ean"]]["price"]
    n = f.get("price") or 0
    if n and a / n > 2:
        sospechosos.append((a / n, f, a))
sospechosos.sort(reverse=True)
print(f"  {len(sospechosos)} productos bajaron mas de 2x estando disponibles")
for r, f, a in sospechosos[:15]:
    print(f"    {r:>6.1f}x  {f['name'][:42]:<42} api {a:>10,.0f} carrito {f['price']:>10,.0f}")

with open(r"D:\Escritorio\MARKETMAX\tests\revision\sospechosos.json", "w",
          encoding="utf-8") as fh:
    json.dump([{"ratio": r, "name": f["name"], "ean": f["ean"],
                "link": f.get("link"), "api": a, "carrito": f["price"]}
               for r, f, a in sospechosos[:40]], fh, ensure_ascii=False, indent=1)
print("\n  guardados los 40 peores en sospechosos.json")
