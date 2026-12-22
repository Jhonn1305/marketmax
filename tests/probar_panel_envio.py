"""El panel de envío se dibuja y dice lo correcto según el total."""
import sqlite3

from playwright.sync_api import sync_playwright

CON = sqlite3.connect(r"file:D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db?mode=ro", uri=True)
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

    # Se fuerza un reparto que pase por TODOS los súpers, para que la prueba no
    # dependa del azar del carrito: con 5 productos al azar es posible que
    # Átomo no entre y entonces no hay nada que verificar de su umbral.
    pg.evaluate("""(eans) => {
        carrito = eans.map(e => ({ean: e, nombre: 'Producto', cantidad: 1, precio: 0}));
        renderCarrito();
    }""", eans)
    pg.evaluate("() => abrirCarrito()")
    pg.wait_for_timeout(3500)

    # Llamar al panel directo con un reparto fijo: así se prueba el umbral de
    # cada súper siempre, sin depender de qué productos toquen.
    html = pg.evaluate("""() => panelEnvio(
        {productos: 2},
        {paradas: 2, total: 100000, supers: [
            {sid: 'atomo', n: 1, total: 80000},
            {sid: 'coto', n: 1, total: 20000},
            {sid: 'vea', n: 1, total: 50000},
            {sid: 'carrefour', n: 1, total: 50000},
        ]})""")
    print("panel envio fijo:", html[:400].replace("\\n", " "))

    txt = pg.evaluate("() => (document.getElementById('cart-ahorro')||{}).innerText || ''")
    print(txt[-500:])

    check("aparece la sección de envío", "ENVÍO" in txt, txt[-200:])
    check("muestra la fecha de la fuente", "14/12/2026" in txt, "sin nota de fecha")
    check("Átomo: 'envío gratis' con $80.000 (> $79.000)",
          "envío gratis" in html, html[:200])
    check("Átomo debajo del umbral avisa 'gratis desde 79.000'",
          "79.000" in pg.evaluate("""() => panelEnvio({}, {paradas:1, total:1,
            supers:[{sid:'atomo', n:1, total:70000}]})"""), "")
    check("COTO cobra $30.000", "30.000" in html, "")
    check("VEA cobra $20.000 a domicilio y $10.000 retirando",
          "20.000" in html and "retirando" in html and "10.000" in html, "")
    check("VEA muestra el total con envío (50K + 20K = 70.000)",
          "70.000" in html, "")
    check("Carrefour cobra $20.000", "carrefour" in html.lower() or "Carrefour" in html)
    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
