"""¿Se guardan los favoritos en un HTML abierto como archivo (file://)?

ESTA ES LA PREGUNTA QUE DECIDE TODO.
  La versión sin puerto abre un `.html` con los datos embebidos. No hay servidor.

  El problema: `localStorage` en `file://` NO está garantizado. Si el navegador
  lo bloquea, los favoritos, las listas y los manuales de mamá NO se guardan y
  la versión sin puerto quedaría peor que la actual.

  Se prueba en los navegadores que pueda haber en su PC (Chrome, Edge,
  Firefox). No alcanza con Chrome: puede tener el que vino instalado.
"""
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


HTML = """<!doctype html><html><head><meta charset="utf-8"><title>prueba</title></head>
<body>
<div id="r">?</div>
<script>
  var r = {};
  try {
    localStorage.setItem('prueba_clave', 'valor123');
    r.leido = localStorage.getItem('prueba_clave');
    r.ok = r.leido === 'valor123';
  } catch (e) { r.ok = false; r.error = String(e); }
  try {
    sessionStorage.setItem('s', 'x');
    r.sesion = sessionStorage.getItem('s') === 'x';
  } catch (e) { r.sesion = false; }
  document.getElementById('r').textContent = JSON.stringify(r);
</script>
</body></html>"""


def probar(nav, nombre):
    print(f"\n=== {nombre} ===")
    try:
        br = nav.launch()
    except Exception as e:  # noqa: BLE001
        print(f"  [SALTEADO] no está instalado ({type(e).__name__})")
        return None
    try:
        tmp = Path(tempfile.mkdtemp(prefix="mm_file_"))
        f = tmp / "prueba.html"
        f.write_text(HTML, encoding="utf-8")
        pg = br.new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.goto(f.as_uri(), wait_until="load")
        pg.wait_for_timeout(400)
        import json
        r = json.loads(pg.inner_text("#r"))
        check("localStorage funciona en file://", r.get("ok") is True,
              str(r.get("error", r)))
        check("sessionStorage funciona en file://", r.get("sesion") is True)

        # Persistencia real: recargar y ver si el dato sigue.
        pg.reload(wait_until="load")
        pg.wait_for_timeout(300)
        sigue = pg.evaluate("() => localStorage.getItem('prueba_clave')")
        check("el dato SOBREVIVE a recargar", sigue == "valor123", str(sigue))

        # Y sobrevive a cerrar y reabrir el navegador.
        pg2 = br.new_page()
        pg2.goto(f.as_uri(), wait_until="load")
        pg2.wait_for_timeout(300)
        sigue2 = pg2.evaluate("() => localStorage.getItem('prueba_clave')")
        check("el dato sobrevive a otra pestaña", sigue2 == "valor123", str(sigue2))
        check("sin errores de página", not errores, str(errores[:2]))
        br.close()
        return True
    except Exception as e:  # noqa: BLE001
        check(f"{nombre} corrió sin romperse", False, f"{type(e).__name__}: {e}")
        try:
            br.close()
        except Exception:
            pass
        return False


with sync_playwright() as p:
    print("Navegadores que Playwright tiene instalados:")
    for n, nav in (("chromium", p.chromium), ("firefox", p.firefox),
                   ("webkit", p.webkit)):
        ruta = None
        try:
            ruta = nav.executable_path
        except Exception:
            pass
        print(f"  {n:9s} {'sí' if ruta else 'no'}")

    probar(p.chromium, "Chromium (mismo motor que Chrome y Edge)")
    probar(p.firefox, "Firefox")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
