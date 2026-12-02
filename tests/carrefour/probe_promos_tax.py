"""Carrefour, paso 17: que trae getAllPromotionsAndTaxes.

Es la operacion GraphQL que la web usa para las promociones (555 KB de
respuesta). Hay que ver su estructura: si trae las promos CON los skus, entonces
se puede bajar todo de una sola llamada: catalogo y promos del mismo lugar.
"""
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

AQUI = Path(__file__).resolve().parent
datos = json.loads((AQUI / "graphql_capturado.json").read_text(encoding="utf-8"))
cuerpo = json.loads(datos["cuerpo"])
nodo = cuerpo["data"]["getAllPromotionsAndTaxes"]

print(f"tipo: {type(nodo).__name__}")
if isinstance(nodo, dict):
    print(f"claves: {list(nodo.keys())}")
    for k, v in nodo.items():
        if isinstance(v, list):
            print(f"\n  {k}: lista de {len(v)}")
            if v:
                print(f"    primer elemento: {json.dumps(v[0], ensure_ascii=False)[:700]}")
        elif isinstance(v, dict):
            print(f"\n  {k}: dict con {list(v.keys())}")
            print(f"    {json.dumps(v, ensure_ascii=False)[:700]}")
        else:
            print(f"  {k}: {v}")
elif isinstance(nodo, list):
    print(f"lista de {len(nodo)}")
    print(json.dumps(nodo[0], ensure_ascii=False, indent=1)[:1200])
