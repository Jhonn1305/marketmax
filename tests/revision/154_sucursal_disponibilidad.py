"""Sonda 67: la disponibilidad POR SUCURSAL y el detalle de la ficha.

La ficha dice "No Disponible" pero todas las APIs dicen available. Entonces la
web lo sabe por otra via. Candidatas:

  A) simulation con `salesChannel` de la sucursal (VEA/Jumbo usan sc=32 por
     sucursal; Carrefour puede tener uno por region).

  B) Los 9 sellers de Mendoza: preguntar producto por seller con regionId.

  C) El detalle que aparece en la ficha: "2do al 80% Carrefour crédito" y
     "Precio sin Impuestos Nacionales: $ 1.825,62 c/u".
     OJO: 8.836,00 * 0,75 = 6.627. Y 1.825,62 * 1,21 = 2.209,00.
     Ese 2.209 es el ListPrice que devuelve la API! O sea que el precio de la
     ficha (8.836 por 100 G) NO es el precio del producto de 25 grs.

  D) Pedir el producto con `fq=sellerId:X` para cada seller de Mendoza.

Tambien se verifica si "No Disponible" depende de la SUCURSAL: la web guarda
la sucursal en el navegador. Se pide la ficha con Playwright y se mira si
cambia al elegir sucursal.
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
SKU = "249043"
EAN = "8445291565364"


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
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"


print("=" * 78)
print("A) SALES CHANNELS: probar sc=1 y sc=3 en el catalogo")
print("=" * 78)
for sc in ("1", "3"):
    st, b = pedir(f"/api/catalog_system/pub/products/search"
                  f"?fq=alternateIds_Ean:{EAN}&sc={sc}")
    if st != 200:
        print(f"  sc={sc}: HTTP {st}")
        continue
    for p in json.loads(b):
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"  sc={sc} seller={s.get('sellerId')} "
                      f"IsAvailable={co.get('IsAvailable')} "
                      f"Price={co.get('Price')}")

print("\n" + "=" * 78)
print("B) LOS 9 SELLERS DE MENDOZA")
print("=" * 78)
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
sellers = []
if st == 200:
    reg = json.loads(b)
    sellers = [(s.get("id"), s.get("name")) for s in (reg[0].get("sellers") or [])]
for sid, nombre in sellers:
    st, b = pedir(f"/api/catalog_system/pub/products/search"
                  f"?fq=alternateIds_Ean:{EAN}&fq=sellerId:{sid}&sc=1")
    if st != 200:
        continue
    n = 0
    for p in json.loads(b):
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != str(sid):
                    continue
                co = s.get("commertialOffer") or {}
                n += 1
                print(f"  {sid:<18} {str(nombre)[:24]:<24} "
                      f"avail={co.get('IsAvailable')} price={co.get('Price')}")
    if not n:
        print(f"  {sid:<18} {str(nombre)[:24]:<24} (no lo vende)")

print("\n" + "=" * 78)
print("C) LAS CUENTAS DE LA FICHA")
print("=" * 78)
print("  ficha dice      : $ 8.836,00 por 100 G.")
print("  sin imp. c/u    : $ 1.825,62")
print(f"  1.825,62 * 1,21 = {1825.62 * 1.21:,.2f}   <- si da 2.209 es el ListPrice")
print("  API ListPrice   : 2209.0")
print(f"  8.836,00 es de  : {8836/ (2209/100):.0f} grs si fuera el mismo precio/kilo")
print("  o sea: el 8.836 de la ficha NO es el precio de 25 grs")

print("\n" + "=" * 78)
print("D) LA FICHA CON DETALLE: buscar la fuente del 'No Disponible'")
print("=" * 78)
import asyncio


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        capturas = {}

        async def guardar(r):
            u = r.url
            if any(k in u for k in ("availability", "simulation", "regions",
                                    "seller", "pickup", "logistics")):
                try:
                    capturas[u.split("?")[0][-60:]] = (await r.text())[:400]
                except Exception:  # noqa: BLE001
                    pass

        pg.on("response", guardar)
        await pg.goto(f"{BASE}/nestle-chocolate-semiamargo-25-grs-764049/p",
                      wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(8000)
        txt = await pg.evaluate("() => document.body.innerText")
        for kw in ("No Disponible", "sin stock", "Agregar", "retiro"):
            if kw.lower() in txt.lower():
                i = txt.lower().find(kw.lower())
                print(f"  la ficha dice {kw!r}: ...{txt[max(0,i-90):i+90]!r}...")
        print("\n  pedidos capturados:")
        for k, v in list(capturas.items())[:8]:
            print(f"    {k}")
            print(f"      {v[:160]}")
        await b.close()


asyncio.run(main())
