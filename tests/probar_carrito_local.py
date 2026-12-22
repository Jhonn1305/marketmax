"""El carrito y el panel funcionan en el .html (sin servidor)."""
import json
import sqlite3
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")
CON = sqlite3.connect(r"file:D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db?mode=ro", uri=True)
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


eans = [r[0] for r in CON.execute("""
  SELECT ean FROM store_prices WHERE available = 1 AND price > 0
  GROUP BY ean HAVING COUNT(DISTINCT store_id) >= 2
    AND MAX(price) > MIN(price) * 1.3 AND MIN(price) > 1000
  LIMIT 5
""")]

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1400, "height": 1000})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(3000)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    r = pg.evaluate("""async (eans) => {
        const res = await fetch('/api/cart/calcular', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({items: eans.map(e => ({ean: e, cantidad: 1}))}),
        });
        return {status: res.status, body: await res.json()};
    }""", eans)
    print("status:", r["status"])
    s = (r["body"] or {}).get("super_de_la_lista") or {}
    print("por súper:", [(x["sid"], x["n"], round(x["total"])) for x in s.get("por_super", [])])
    if s.get("reparto"):
        print("reparto:", s["reparto"]["paradas"], "paradas,", round(s["reparto"]["total"]))
        print("ahorro:", s.get("ahorro_reparto"))

    check("NO contesta 503 (antes pedía el servidor)", r["status"] == 200, r["status"])
    check("calcula el carrito", (r["body"] or {}).get("total", 0) > 0, r["body"].get("total"))
    check("trae el desglose por producto", len(r["body"].get("detalle", [])) == len(eans))
    check("trae el mejor súper", bool(s.get("por_super")), str(s.keys())[:60])
    check("trae el reparto", bool(s.get("reparto")), "")
    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
