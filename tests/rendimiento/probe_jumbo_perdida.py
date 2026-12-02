"""Jumbo: donde se pierden los ~8000 productos (plan dice 20181, salen 11770).

Se ejecuta el plan real y se cuenta:
  - cuerpos None
  - cuerpos con 0 items
  - items crudos leidos
  - items descartados porque vinieron repetidos (mismo productId)
  - items descartados por slim() (sin stock / sin EAN / sin precio)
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

from http_rapido import Sesion, pedir_varios  # noqa: E402

ses = Sesion(J.HOST, headers=J.H, timeout=60)
try:
    arbol = ses.json(J.TREE) or []
    consultas = J._planificar(arbol)
finally:
    ses.cerrar()

tareas = []
for fqs, n, e in consultas:
    for desde in range(0, min(n, J.TOPE_PRODUCTOS), J.PAGINA):
        tareas.append((J._url(fqs, desde, desde + J.PAGINA - 1), e))

print(f"\n{len(tareas)} paginas")
cuerpos = pedir_varios(J.HOST, J.H, [r for r, _ in tareas], hilos=J.MAX_WORKERS, timeout=60)

nulos = vacios = 0
crudos = 0
vistos_pid = set()
repetidos = 0
descartados_slim = 0
ok = 0
por_cat = {}
for (ruta, etiqueta), c in zip(tareas, cuerpos):
    if c is None:
        nulos += 1
        continue
    try:
        datos = json.loads(c)
    except Exception:
        nulos += 1
        continue
    if not datos:
        vacios += 1
        continue
    crudos += len(datos)
    for prod in datos:
        pid = prod.get("productId")
        if pid in vistos_pid:
            repetidos += 1
            continue
        vistos_pid.add(pid)
        p = J.slim(prod)
        if not p:
            descartados_slim += 1
            continue
        ok += 1
        por_cat[etiqueta] = por_cat.get(etiqueta, 0) + 1

print(f"cuerpos None={nulos}  vacios={vacios}")
print(f"items crudos={crudos}  productId repetidos={repetidos}")
print(f"descartados por slim (sin stock/sin EAN)={descartados_slim}")
print(f"productos validos={ok}")
print(f"\ncapacidad total = {len(tareas) * 50}")
