"""El panel "¿dónde comprar esta lista?" se dibuja de verdad en la página."""
import json
import sqlite3
import urllib.request

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
CON = sqlite3.connect(r"file:D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db?mode=ro", uri=True)
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


# Productos que COTO tiene (así un súper cubre la lista entera)
eans = [r[0] for r in CON.execute("""
    SELECT p.ean FROM products p
    JOIN store_prices s ON s.ean = p.ean AND s.store_id = 'coto'
    WHERE s.available = 1 AND s.price > 0
      AND (SELECT COUNT(DISTINCT store_id) FROM store_prices
           WHERE ean = p.ean AND available = 1 AND price > 0) >= 2
    LIMIT 6
""")]
print("carrito:", len(eans), "productos")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1400, "height": 1000})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    # Llenar el carrito y abrirlo
    pg.evaluate("""(eans) => {
        carrito = eans.map(e => ({ean: e, nombre: 'Producto ' + e.slice(-5),
                                  cantidad: 1, precio: 0}));
        renderCarrito();
    }""", eans)
    pg.evaluate("() => abrirCarrito()")
    pg.wait_for_timeout(3500)

    txt = pg.evaluate("""() => {
        const el = document.getElementById('cart-ahorro');
        return el ? (el.innerText || '') : '';
    }""")
    print("\n--- lo que se ve ---")
    print(txt[:900])

    check("aparece el panel", "DÓNDE COMPRAR ESTA LISTA" in txt, txt[:200])
    check("lista los súpers", any(s in txt for s in ("VEA", "COTO", "Jumbo", "Carrefour", "Átomo")))
    check("dice cuántos productos tiene cada uno", "/6" in txt or "/ 6" in txt, txt[:300])
    check("dice si uno tiene la lista completa o hay que repartir",
          ("tiene toda la lista" in txt) or ("Ningún súper tiene la lista completa" in txt),
          txt[:400])
    check("muestra el reparto", "SI REPARTÍS LA COMPRA" in txt, txt[:400])
    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
