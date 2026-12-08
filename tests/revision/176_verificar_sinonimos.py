"""Confirma que los sinonimos llegan y caen DEBAJO de los resultados exactos."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def pedir(q, limit=200):
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode({"q": q, "limit": limit}))
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


for q, alt in [("queso crema", "untable"), ("queso untable", "crema"),
               ("pure de tomate", "pulpa"), ("lavandina", "cloro")]:
    d = pedir(q)
    rows = d["rows"]
    nombres = [f["name"].lower() for f in rows]
    exacto = [n for n in nombres if q.split()[0] in n and all(
        w in n for w in q.split())]
    print(f"=== {q!r}: {d.get('total')} total (pedidos {len(rows)}) ===")

    # Posicion del primer resultado que viene SOLO por sinonimo.
    primera_alt = None
    for i, n in enumerate(nombres):
        palabras_q = q.split()
        tiene_exacto = all(w in n for w in palabras_q)
        if not tiene_exacto and alt in n:
            primera_alt = i
            break

    print(f"  resultados exactos (todas las palabras de la consulta): {len(exacto)}")
    if primera_alt is None:
        print(f"  ninguna coincidencia solo por '{alt}' en esta pagina")
    else:
        print(f"  primer resultado por '{alt}': posicion {primera_alt + 1}")
        print(f"    -> {rows[primera_alt]['name'][:60]}")
    print()
