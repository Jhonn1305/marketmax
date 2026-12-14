"""El panel de envío se dibuja y dice lo correcto según el total."""
import sqlite3

from playwright.sync_api import sync_playwright

CON = sqlite3.connect(r"file:D:\Escritorio\MARKETMAX\db\marketmax.db?mode=ro", uri=True)
BASE = "http://127.0.0.1:3000"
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
  ORDER BY RANDOM() LIMIT 5
""")]

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1400, "height": 1100})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    pg.evaluate("""(eans) => {
        carrito = eans.map(e => ({ean: e, nombre: 'Producto', cantidad: 1, precio: 0}));
        renderCarrito();
    }""", eans)
    pg.evaluate("() => abrirCarrito()")
    pg.wait_for_timeout(3500)

    txt = pg.evaluate("() => (document.getElementById('cart-ahorro')||{}).innerText || ''")
    print(txt[-600:])

    check("aparece la sección de envío", "ENVÍO A DOMICILIO" in txt, txt[-200:])
    check("dice la fecha de la fuente", "14/12/2026" in txt, "sin nota de fecha")
    check("muestra el aviso por súper", ("falta" in txt) or ("envío gratis" in txt))
    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
