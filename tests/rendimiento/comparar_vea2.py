"""Los 76 'perdidos' de VEA: estan disponibles en el JSONL viejo o no?

Si casi todos son available=False, no es regresion: son productos que salieron
del catalogo (o cambiaron de EAN/categoria) entre las 08:08 y ahora.
"""
import json

def cargar(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if l:
            o = json.loads(l)
            d[o["id"]] = o
    return d


viejo = cargar("VEA/vea_catalogo_v4.jsonl.bak")
nuevo = cargar("VEA/vea_catalogo_v4.jsonl")
perdidos = [viejo[k] for k in set(viejo) - set(nuevo)]
nuevos = [nuevo[k] for k in set(nuevo) - set(viejo)]

print(f"perdidos={len(perdidos)}  nuevos={len(nuevos)}")
dis_v = sum(1 for o in perdidos if o.get("available"))
dis_n = sum(1 for o in nuevos if o.get("available"))
print(f"  perdidos disponibles={dis_v} de {len(perdidos)}")
print(f"  nuevos disponibles  ={dis_n} de {len(nuevos)}")

# EANs: los perdidos, aparecen con otro id?
eans_nuevo = {o["ean"] for o in nuevo.values() if o.get("ean")}
mismo_ean = [o for o in perdidos if o.get("ean") in eans_nuevo]
print(f"  de los perdidos, siguen existiendo por EAN: {len(mismo_ean)}")
eans_viejo = {o["ean"] for o in viejo.values() if o.get("ean")}
nuevos_con_ean_previo = [o for o in nuevos if o.get("ean") in eans_viejo]
print(f"  de los nuevos, ya estaban por EAN: {len(nuevos_con_ean_previo)}")

print("\n--- precios de los perdidos disponibles ---")
for o in [x for x in perdidos if x.get("available")][:10]:
    print(f"  {str(o['name'])[:46]:46} ${o['price']}")
