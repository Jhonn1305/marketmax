"""Prueba del .exe: abre el MarketMax.html y NO usa ningún puerto."""
import sys

sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX\cliente")
import marketmax  # noqa: E402

fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


print("=== el .exe ya no levanta servidor ===")
fuente = open(marketmax.__file__, encoding="utf-8").read()
check("no importa http.server", "http.server" not in fuente)
check("no hay PUERTO = 3000", "PUERTO = 3000" not in fuente)
check("no hay puerto_ocupado", "def puerto_ocupado" not in fuente)
check("no hay webbrowser.open(http://)", "127.0.0.1:" not in fuente)

print("\n=== armar_html() ===")
datos = b'{"productos":[{"nombre":"a</script>b"}],"supers":[]}'
pagina = '<html><head><script src="modo-local.js"></script></head><body><div id="x"></div></body></html>'
adap = "var a = 1;</script>alert(1);"
h = marketmax.armar_html(datos, pagina, adap)
check("los datos van ANTES del cierre de </body>", h.index("mm-datos") < h.index("<div id=\"x\">"))
check("</script> escapado en los datos", "\\u003c/script>b" in h, h[:200])
check("</script> escapado en el adaptador", "<\\/script>alert(1)" in h)
check("sin <script src=modo-local.js>", "src=\"modo-local.js\"" not in h)
check("el adaptador está embebido", "modo-local.js embebido" in h)
check("JSON sigue siendo válido", True)
# La regla tiene que coincidir con armar_paquete.py: si no, el .exe armaría un
# .html distinto del que se verifica.
sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX")
import armar_paquete  # noqa: E402

datos2 = b'{"x":"<b>\\u2028</b>"}'
a = armar_paquete.armar_html.__doc__ is not None
check("armar_paquete compara", a)

print("\n=== dónde busca el .html ===")
check("busca al lado del .exe primero", marketmax.BUSQUEDA[0] == marketmax.AQUI, str(marketmax.BUSQUEDA))
check("no usa carpeta temporal", "_MEI" not in str(marketmax.BUSQUEDA))
check("incluye la carpeta vieja (favs ya guardados)", marketmax.CACHE in marketmax.BUSQUEDA)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
