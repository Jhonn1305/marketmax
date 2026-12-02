"""El grafico: por que se ve congelado y sin Jumbo.

El servidor devuelve datos correctos (12 fechas, supers por producto).
El problema esta en el frontend. Hipotesis:
  1. `renderChart()` solo repinta las metricas de VEA y COTO (linea 1074),
     asi que Jumbo y Carrefour nunca llenan su columna.
  2. el `filteredData` del periodo 30 dias deja UNA sola fecha si el historial
     es corto, y con un punto por serie el grafico parece "el mismo".
  3. al abrir un producto despues de otro, `currentChart.destroy()` corre pero
     si `currentHistoryData` se pisa antes de render, queda el viejo.

Se reproduce con Playwright: abrir Ver mas en DOS productos distintos y
comparar el contenido del canvas / las series del Chart.
"""
import asyncio
import json
import sys
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

API = "http://127.0.0.1:3000"


async def main():
    with urllib.request.urlopen(f"{API}/api/products?supers=vea,coto,jumbo,carrefour&limit=40",
                                timeout=60) as r:
        d = json.loads(r.read())
    # dos productos distintos con Jumbo
    con_jumbo = [x for x in d["rows"] if "jumbo" in (x.get("prices") or {})]
    if len(con_jumbo) < 2:
        print("no hay 2 productos con jumbo")
        return
    p1, p2 = con_jumbo[0], con_jumbo[1]
    print(f"producto 1: {p1['ean']} {p1['name'][:40]}")
    print(f"producto 2: {p2['ean']} {p2['name'][:40]}")

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1600, "height": 1000})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("""() => {
            const m = document.querySelector('#auth-modal'); if (m) m.close();
        }""")
        await pg.wait_for_timeout(500)

        for i, prod in enumerate((p1, p2), 1):
            await pg.evaluate("""({ean, name}) => openDetails(ean, name)""",
                              {"ean": prod["ean"], "name": prod["name"]})
            await pg.wait_for_timeout(3500)

            info = await pg.evaluate("""() => {
                const c = currentChart;
                if (!c) return {error: 'no hay currentChart'};
                return {
                    labels: c.data.labels,
                    series: c.data.datasets.map(d => ({
                        label: d.label,
                        n: (d.data||[]).length,
                        valores: (d.data||[]).slice(-2)
                    })),
                    filasMetricas: [...document.querySelectorAll('#metrics-head th')].map(t => t.innerText),
                    columnasBody: [...document.querySelectorAll('#metrics-body tr:first-child td')].map(t => t.innerText),
                };
            }""")
            print(f"\n--- producto {i} ---")
            print(f"  labels: {info.get('labels')}")
            for s in info.get("series", []):
                print(f"  serie {s['label']:10} n={s['n']:<3} ultimos={s['valores']}")
            print(f"  encabezado metricas: {info.get('filasMetricas')}")
            print(f"  fila 'Var:' del cuerpo: {info.get('columnasBody')}")
            await pg.evaluate("""() => {
                const d = document.getElementById('details-modal'); if (d) d.close();
            }""")
            await pg.wait_for_timeout(600)

        print(f"\nerrores de consola: {len(errores)}")
        for e in errores[:5]:
            print("  ", str(e)[:160])
        await b.close()


asyncio.run(main())
