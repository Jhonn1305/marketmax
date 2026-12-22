"""El MarketMax.html tiene que funcionar SIN SERVIDOR y SIN PUERTO.

Es la versión que va a usar mamá. Se abre como archivo (file://), sin .exe, sin
nada escuchando en ningún puerto. Si algo de esto falla, la versión sin puerto
es peor que la actual y no hay que mandarla.

Se prueba en Chromium y Firefox, porque no sabemos cuál tiene ella.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
HTML = BASE / "dist" / "MarketMax.html"
fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


def probar(nav, nombre):
    global fallas
    print(f"\n=== {nombre} ===")
    try:
        br = nav.launch()
    except Exception as e:  # noqa: BLE001
        print(f"  [SALTEADO] {type(e).__name__}")
        return
    try:
        pg = br.new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))

        # Se abre como ARCHIVO: nada de http, nada de servidor.
        pg.goto(HTML.as_uri(), wait_until="networkidle")
        pg.wait_for_timeout(2500)

        # Cerrar los modales que se abren solos la primera vez.
        pg.evaluate("""() => {
            localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
            for (const id of ['localidad-modal','auth-modal']) {
              const d = document.getElementById(id); if (d && d.open) d.close(); }
        }""")
        pg.wait_for_timeout(500)

        # 1. Los datos cargaron desde el <script> embebido.
        st = pg.evaluate("""async () => {
            const r = await fetch('/api/stats');
            return await r.json();
        }""")
        check("hay productos", st.get("total", 0) > 1000, str(st.get("total")))
        check("modo local", st.get("modo") == "local", str(st.get("modo")))

        # 2. Los 5 supers (lo que estaba roto en la PC de mamá).
        supers = pg.evaluate("""async () => (await fetch('/api/stores')).json()""")
        ids = [s.get("id") for s in supers]
        check("los 5 supers", len(ids) == 5, str(ids))
        check("están VEA, COTO, Jumbo, Carrefour y Átomo",
              ids == ["vea", "coto", "jumbo", "carrefour", "atomo"], str(ids))

        # 3. El semáforo de arriba.
        h = pg.evaluate("""async () => (await fetch('/api/health')).json()""")
        check("el semáforo trae los 5", len(h) == 5, str(list(h.keys())))
        check("VEA con productos", (h.get("vea") or {}).get("total", 0) > 1000,
              str((h.get("vea") or {}).get("total")))

        # 4. Comparaciones: productos con diferencia de precio.
        rows = pg.evaluate("""async () => {
            const d = await fetch('/api/products?vista=diff&limit=5').then(r => r.json());
            return d.rows || [];
        }""")
        check("hay productos con diferencia", len(rows) > 0, str(len(rows)))
        if rows:
            r0 = rows[0]
            precios = r0.get("prices") or {}
            n = len([k for k, v in precios.items() if v.get("available") == 1])
            check("un producto trae precios de varios súpers", n >= 2,
                  f"{n} súpers")

        # 5. Los gráficos (la ruta /api/history/<ean>).
        ean = rows[0]["ean"] if rows else None
        if ean:
            hist = pg.evaluate("""async (e) =>
                (await fetch('/api/history/' + e)).json()""", ean)
            # La forma tiene que ser la del servidor: una LISTA de
            # {date, prices:{super:{price,available}}}. La pagina hace
            # `[...currentHistoryData]`; con un objeto tira
            # "currentHistoryData is not iterable" y el grafico queda en blanco
            # aunque la ruta conteste 200 (seccion 54).
            check("el historial es una lista (como el servidor)",
                  isinstance(hist, list), str(type(hist)))
            check("el historial tiene datos (gráfico)",
                  isinstance(hist, list) and len(hist) > 0,
                  str(hist)[:80])
            if isinstance(hist, list) and hist:
                check("cada fila trae date + prices",
                      all(isinstance(f, dict) and "date" in f and "prices" in f
                          for f in hist[:3]), str(hist[:1])[:120])
            links = pg.evaluate("""async (e) =>
                (await fetch('/api/product_links/' + e)).json()""", ean)
            check("los links por súper tienen datos",
                  isinstance(links, dict) and len(links) > 0, str(links)[:80])

        # 6. Gestionar sigue andando.
        cfg = pg.evaluate("""async () =>
            (await fetch('/api/manual_config')).json()""")
        check("Gestionar responde", "ocultos" in cfg, str(cfg))

        # 7. LOS FAVORITOS SE GUARDAN Y SOBREVIVEN A RECARGAR.
        ok = pg.evaluate("""async () => {
            const r = await fetch('/api/watchlist', {method:'POST',
              headers:{'Content-Type':'application/json'},
              body: JSON.stringify({ean:'TEST-FAV-1', list_name:'Favoritos'})});
            return r.ok;
        }""")
        check("se puede guardar un favorito", ok is True, str(ok))
        pg.reload(wait_until="networkidle")
        pg.wait_for_timeout(2000)
        favs = pg.evaluate("""async () =>
            (await fetch('/api/watchlist')).json()""")
        tiene = any(f.get("ean") == "TEST-FAV-1" for f in (favs or []))
        check("EL FAVORITO SOBREVIVE A RECARGAR", tiene, str(favs)[:120])

        check("sin errores de JS", not errores, str(errores[:2]))
    finally:
        try:
            br.close()
        except Exception:
            pass


with sync_playwright() as p:
    probar(p.chromium, "Chromium (Chrome / Edge)")
    probar(p.firefox, "Firefox")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
