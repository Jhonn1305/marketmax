"""Instrumenta el PLAN de Jumbo: cuantas paginas por consulta y su total real.

11770 productos con 437 paginas (21850 de capacidad) y 20181 esperados.
Se imprime cada consulta con su total y cuantas paginas se le asignaron, para
ver donde se pierde.
"""
import sys
import importlib.util
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location("Jumbo", BASE / "JUMBO" / "Jumbo.py")
J = importlib.util.module_from_spec(spec)
spec.loader.exec_module(J)

from http_rapido import Sesion  # noqa: E402

ses = Sesion(J.HOST, headers=J.H, timeout=60)
try:
    arbol = ses.json(J.TREE) or []
    consultas = J._planificar(arbol)
finally:
    ses.cerrar()

print(f"\n{len(consultas)} consultas")
cap = 0
esperado = 0
for fqs, n, etiqueta in consultas:
    if n <= J.TOPE_PRODUCTOS:
        paginas = -(-n // J.PAGINA)
        cap += paginas * J.PAGINA
        esperado += n
        if paginas > 1:
            print(f"  {etiqueta[:22]:22} n={n:<6} paginas={paginas}")
    else:
        print(f"  !! {etiqueta[:22]:22} n={n:<6} SUPERA el tope, se recorta a {J.TOPE_PRODUCTOS}")
        cap += J.TOPE_PRODUCTOS
        esperado += J.TOPE_PRODUCTOS
print(f"\ncapacidad de paginas: {cap}")
print(f"productos esperados:  {esperado}")
