"""Carrefour, paso 16: el GraphQL que lista productos.

Se vio que la grilla viene de /_v/private/graphql/v1 (555 KB). Hay que ver:
  - que operacion es y si trae teasers/promos
  - los campos de precio y descuento exactos
Se guarda el POST completo (headers + body) para poder repetirlo por fuera del
navegador.
"""
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
SALIDA = Path(__file__).resolve().parent / "graphql_capturado.json"


async def main():
    capturados = []
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(
            viewport={"width": 1400, "height": 900}, locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        pag = await ctx.new_page()

        async def al_responder(resp):
            if "_v/private/graphql/v1" not in resp.url:
                return
            req = resp.request
            cuerpo = ""
            try:
                cuerpo = await resp.text()
            except Exception:
                pass
            capturados.append({
                "url": resp.url,
                "post_data": req.post_data,
                "headers": {k: v for k, v in (req.headers or {}).items()
                            if k.lower() in ("content-type", "x-vtex-operation-id",
                                             "x-vtex-caller", "accept")},
                "status": resp.status,
                "bytes": len(cuerpo),
                "cuerpo": cuerpo,
            })

        pag.on("response", al_responder)
        await pag.goto(f"https://{HOST}/almacen", wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(10000)
        await nav.close()

    print(f"{len(capturados)} respuestas GraphQL\n")
    grande = max(capturados, key=lambda c: c["bytes"]) if capturados else None
    if not grande:
        print("no se capturo ninguna")
        return

    print(f"=== la mas grande: {grande['bytes']} B ===")
    print(f"  url: {grande['url'][:160]}")
    print(f"  headers: {grande['headers']}")
    body = grande["post_data"]
    print(f"\n  POST body ({len(body or '')} chars):")
    if body:
        try:
            b = json.loads(body)
            print(f"    claves: {list(b.keys())}")
            print(f"    operationName: {b.get('operationName')}")
            v = b.get("variables") or {}
            print(f"    variables: {json.dumps(v, ensure_ascii=False)[:400]}")
            q = b.get("query") or ""
            print(f"    query ({len(q)} chars): {q[:600]}")
            # Buscar campos interesantes en la query
            for clave in ("teaser", "Teaser", "discount", "Discount", "listPrice",
                          "ListPrice", "promotion", "Promotion", "benefit"):
                if clave in q:
                    i = q.find(clave)
                    print(f"    ... '{clave}' en query: {q[max(0,i-80):i+120]}")
        except ValueError:
            print(f"    (no es JSON) {body[:300]}")

    # Analizar el cuerpo
    try:
        d = json.loads(grande["cuerpo"])
        print(f"\n=== respuesta: claves raiz {list(d.keys())} ===")
        datos = d.get("data") or {}
        print(f"  data: {list(datos.keys())[:10]}")
        # buscar productos
        def buscar_prods(o, ruta="", prof=0):
            if prof > 6:
                return None
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("products", "items") and isinstance(v, list) and v:
                        return (f"{ruta}.{k}", v)
                    r = buscar_prods(v, f"{ruta}.{k}", prof + 1)
                    if r:
                        return r
            elif isinstance(o, list):
                for i, v in enumerate(o[:3]):
                    r = buscar_prods(v, f"{ruta}[{i}]", prof + 1)
                    if r:
                        return r
            return None

        hit = buscar_prods(datos)
        if hit:
            ruta, lst = hit
            print(f"\n  productos en {ruta}: {len(lst)}")
            print(f"  claves del primero: {sorted(lst[0].keys())}")
            print(f"\n  muestra:\n{json.dumps(lst[0], ensure_ascii=False, indent=1)[:1800]}")
    except ValueError as e:
        print(f"  no se pudo parsear: {e}")

    SALIDA.write_text(json.dumps(
        {k: (v if k != "cuerpo" else v[:300000]) for k, v in grande.items()},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nguardado {SALIDA.name}")


asyncio.run(main())
