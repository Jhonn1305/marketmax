"""Carrefour, paso 4: abrir la home con Playwright y capturar la sesion.

Es el mismo metodo que funciono con VEA y Jumbo:
  1. abrir el sitio con un navegador real
  2. dejar que setee cookies y segmento
  3. quedarse con `vtex_session` y `vtex_segment`
  4. ver QUE trae el segmento (regionId, channel, salesChannel)

No hace falta iniciar sesion ni elegir sucursal a mano si el sitio asigna una
por defecto al cargar. Si la pagina pide elegir sucursal, se vera aca.
"""
import asyncio
import base64
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
SALIDA = BASE / "tests" / "carrefour" / "carrefour_sesion.json"
URL = "https://www.carrefour.com.ar/"


def decodificar_segmento(valor):
    try:
        relleno = valor.replace("-", "+").replace("_", "/")
        relleno += "=" * (-len(relleno) % 4)
        return json.loads(base64.b64decode(relleno).decode("utf-8"))
    except Exception as e:
        return {"_error": str(e)}


async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(
            viewport={"width": 1400, "height": 900},
            locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
        )
        pag = await ctx.new_page()
        print(f"abriendo {URL} ...")
        await pag.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(9000)

        cookies = await ctx.cookies()
        print(f"\n{len(cookies)} cookies:")
        for c in cookies:
            val = c["value"]
            print(f"  {c['name']:24} {len(val):>6} chars  dom={c['domain']}")

        print("\nlocalStorage:")
        try:
            ls = await pag.evaluate("() => Object.fromEntries(Object.entries(localStorage))")
            for k, v in list(ls.items())[:25]:
                print(f"  {k[:40]:40} {str(v)[:90]}")
        except Exception as e:
            print(f"  error: {e}")

        # Buscar pistas de sucursal / region en la pagina
        print("\n--- pistas de sucursal en el DOM ---")
        for sel in ("[class*=sucursal]", "[class*=store]", "[class*=region]",
                    "[id*=sucursal]", "button"):
            try:
                textos = await pag.eval_on_selector_all(
                    sel, "els => els.slice(0,8).map(e => (e.innerText||'').trim().slice(0,60)).filter(Boolean)")
                textos = [t for t in textos if t]
                if textos:
                    print(f"  {sel:24} {textos[:4]}")
            except Exception:
                pass

        # Guardar las cookies relevantes
        interesan = {c["name"]: c["value"] for c in cookies
                     if c["name"] in ("vtex_session", "vtex_segment", "VtexRCSessionIdv7")}
        sesion = {"cookies": [{"name": k, "value": v, "domain": ".www.carrefour.com.ar"}
                              for k, v in interesan.items()]}
        SALIDA.write_text(json.dumps(sesion, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nguardado en {SALIDA.name}: {list(interesan)}")

        if "vtex_segment" in interesan:
            print("\n--- vtex_segment decodificado ---")
            print(json.dumps(decodificar_segmento(interesan["vtex_segment"]),
                             ensure_ascii=False, indent=1)[:1500])

        await nav.close()


asyncio.run(main())
