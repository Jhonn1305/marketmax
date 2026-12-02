"""Verificacion final de Jumbo: el aceite debe estar SIN STOCK y el catalogo
debe tener los productos que el usuario ve en Godoy Cruz.

Caso testigo: Aceite De Oliva Cocinero Extra Virgen X250cc, SKU 12610508028,
EAN 7790070265104. En la sucursal de Mendoza esta sin stock y a $7900.
"""
import importlib.util
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
spec = importlib.util.spec_from_file_location("Jumbo", BASE / "JUMBO" / "Jumbo.py")
J = importlib.util.module_from_spec(spec)
spec.loader.exec_module(J)

from http_rapido import Sesion  # noqa: E402

OBJETIVO = "7790070265104"

if __name__ == "__main__":
    # 1. En el JSONL recien generado NO debe estar (sin stock)
    with open(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", encoding="utf-8") as f:
        lineas = [json.loads(l) for l in f if l.strip()]
    eans = {o["ean"] for o in lineas}
    print(f"catalogo: {len(lineas)} productos")
    print(f"  aceite {OBJETIVO} en el JSONL: {'SI (MAL)' if OBJETIVO in eans else 'NO (correcto, sin stock)'}")

    # 2. consultado directo, debe decir sin stock
    ses = Sesion(J.HOST, headers=J.H, timeout=60)
    try:
        fqs = [f"sku:{'12610508028'}"]
        import urllib.parse
        qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
        d = ses.json(f"{J.S}?{qs}&sc=32&_from=0&_to=4")
        if d:
            for p in d:
                precio, lista, disp = J._precio(p)
                print(f"  consulta directa: {p.get('productName')[:44]} precio=${precio} disponible={disp}")
                print(f"    -> slim() lo devuelve: {J.slim(p) is not None}")
    finally:
        ses.cerrar()

    # 3. un producto que SI tiene stock (escobillon) debe estar
    print("\n  productos de ejemplo del JSONL:")
    for o in lineas[:3]:
        print(f"    {o['ean']:15} {str(o['name'])[:44]:44} ${o['price']}")
