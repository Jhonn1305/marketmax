"""¿El .html que arma el .exe desde el Release trae los 5 supers?

Es el respaldo de la sección 53: si a mamá le llega la carpeta sin el .html, el
.exe lo baja y lo arma. Ese .html tiene que servir; si el Release está viejo
(sección 52: `supers: []`), el respaldo armaría la página rota otra vez.
"""
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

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


tag, url = marketmax.ultimo_release()
print(f"release: {tag}")
check("hay un release con zip", bool(url), str(url))

if url:
    req = urllib.request.Request(url, headers={"User-Agent": "MarketMax"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    print(f"  {len(data) / 1024 / 1024:.1f} MB")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        datos = z.read("datos.json")
        pagina = z.read("index.html").decode("utf-8")
        adaptador = z.read("modo-local.js").decode("utf-8")

    h = marketmax.armar_html(datos, pagina, adaptador)
    m = re.search(r'id="mm-datos">(.*?)</script>', h, re.S)
    d = json.loads(m.group(1))
    ids = [s.get("id") for s in (d.get("supers") or [])]
    print(f"  supers del Release: {ids}")
    print(f"  productos: {len(d.get('productos') or [])}")
    check("el Release trae los 5 supers", len(ids) == 5,
          "el respaldo armaría una página SIN comparaciones (sección 52)")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
