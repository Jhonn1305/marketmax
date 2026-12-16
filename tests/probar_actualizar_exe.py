"""Seccion 73: el .exe baja solo el paquete del dia si el Release es mas nuevo.

Antes solo bajaba si NO habia MarketMax.html ("una sola vez"): una PC quedaba
con la foto del dia que se armo (el 16/12 tenia datos del 14). Ahora compara
el tag del ultimo Release (`datos-YYYY-MM-DD`) con la fecha de su
version.json y, si cambian, baja y rearma. Sin internet NO rompe.

Prueba sin red: se falsifican `ultimo_release` y `bajar_y_armar`.
"""
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "cliente"))
import marketmax as M  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    M.BUSQUEDA = [td]
    M.AQUI = td
    html = td / "MarketMax.html"
    html.write_text("<html></html>", encoding="utf-8")
    (td / "version.json").write_text('{"fecha_datos": "2026-12-14"}', encoding="utf-8")

    # 1. Release más nuevo -> baja y devuelve el nuevo
    bajadas = []

    def bajar_falso():
        bajadas.append(1)
        version = '{"fecha_datos": "2026-12-16"}'
        (td / "version.json").write_text(version, encoding="utf-8")
        return html

    M.bajar_y_armar = bajar_falso
    M.ultimo_release = lambda: ("datos-2026-12-16", "https://x/zip")
    check("fecha local se lee del version.json", M.fecha_local() == "2026-12-14")
    res = M.actualizar_si_hay_nueva()
    check("Release más nuevo -> baja el paquete", len(bajadas) == 1 and res == html)
    check("quedó la fecha nueva", M.fecha_local() == "2026-12-16")

    # 2. Misma fecha -> no baja
    bajadas.clear()
    M.ultimo_release = lambda: ("datos-2026-12-16", "https://x/zip")
    res = M.actualizar_si_hay_nueva()
    check("misma fecha -> no baja nada", len(bajadas) == 0 and res == html)

    # 3. Sin internet / sin release -> abre el que hay
    bajadas.clear()
    M.ultimo_release = lambda: (None, None)
    res = M.actualizar_si_hay_nueva()
    check("sin Release -> abre el html actual", len(bajadas) == 0 and res == html)

    # 4. si bajar falla -> no rompe, abre el actual
    bajadas.clear()
    M.ultimo_release = lambda: ("datos-2026-12-17", "https://x/zip")
    M.bajar_y_armar = lambda: None
    res = M.actualizar_si_hay_nueva()
    check("si bajar falla -> abre el actual", res == html)


print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
