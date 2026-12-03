"""Sonda 18: la sucursal elegida vive en el `orderForm` de la sesion.

Al abrir la web, el navegador pide GET /api/checkout/pub/orderForm. Ese objeto
guarda el carrito Y la logistica elegida (sucursal de retiro o envio).

Si ahi esta la sucursal de "MAXI San Martin 169", entonces:
  - se puede obtener el id de esa sucursal
  - y se puede simular el carrito CON esa logistica, que es el stock que ve
    el cliente

Se abre la web, se captura el orderForm y se mira que trae.
"""
import asyncio
import json

URL = "https://www.carrefour.com.ar/"


async def main():
    from playwright.async_api import async_playwright

    capturas = {}

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()

        async def guardar(r):
            u = r.url
            if "orderForm" in u or "pickup" in u.lower() or "logisticsInfo" in u:
                try:
                    capturas[r.request.method + " " + u.split("?")[0]] = await r.text()
                except Exception:
                    pass

        pg.on("response", guardar)
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(12000)

        print("=" * 78)
        print("RESPUESTAS CAPTURADAS")
        print("=" * 78)
        for k, v in capturas.items():
            print(f"  {k[:90]}  ({len(v)} bytes)")

        # analizar el orderForm
        for k, v in capturas.items():
            if "orderForm" not in k:
                continue
            try:
                d = json.loads(v)
            except ValueError:
                continue
            print("\n" + "=" * 78)
            print(f"ORDERFORM de {k}")
            print("=" * 78)
            print(f"  orderFormId: {d.get('orderFormId')}")
            print(f"  salesChannel: {d.get('salesChannel')}")
            print(f"  storeId: {d.get('storeId')}")

            # shippingData -> logistica elegida
            sd = d.get("shippingData") or {}
            print(f"  shippingData.logisticsInfo: {len(sd.get('logisticsInfo') or [])}")
            for li in (sd.get("logisticsInfo") or [])[:3]:
                print(f"     itemIndex={li.get('itemIndex')} "
                      f"selectedSla={li.get('selectedSla')} "
                      f"slas={[s.get('id') for s in (li.get('slas') or [])][:5]}")

            # la direccion / punto de retiro
            addr = sd.get("address") or {}
            print(f"  address: {json.dumps(addr, ensure_ascii=False)[:200]}")

            # selectedAddresses
            for sa in (sd.get("selectedAddresses") or [])[:2]:
                print(f"  selectedAddress: {json.dumps(sa, ensure_ascii=False)[:250]}")

            # buscar ids de sucursal
            import re
            ids = sorted(set(re.findall(r"carrefourar\d{4}", v)))
            print(f"  ids de sucursal en el orderForm: {ids}")

            # buscar nombres
            for kw in ("San Mart", "MAXI", "Mendoza"):
                if kw in v:
                    i = v.find(kw)
                    print(f"  >>> aparece {kw!r}: ...{v[max(0,i-150):i+150]}...")

        # texto que muestre la sucursal en pantalla
        txt = await pg.evaluate("() => document.body.innerText")
        for kw in ("San Mart", "MAXI", "Sucursal", "sucursal", "Mendoza", "Entrega", "Retiro"):
            if kw in txt:
                i = txt.find(kw)
                print(f"\n  PANTALLA menciona {kw!r}: "
                      f"{txt[max(0,i-80):i+120]!r}")

        await ctx.close()
        await b.close()


asyncio.run(main())
