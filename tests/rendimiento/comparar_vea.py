"""Compara el VEA nuevo contra el respaldo anterior."""
import json

def cargar(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if not l:
            continue
        o = json.loads(l)
        d[o["id"]] = o
    return d


viejo = cargar("VEA/vea_catalogo_v4.jsonl.bak")
nuevo = cargar("VEA/vea_catalogo_v4.jsonl")
print(f"viejo={len(viejo)}  nuevo={len(nuevo)}")
print(f"  disponibles viejo={sum(1 for o in viejo.values() if o['available'])}"
      f"  nuevo={sum(1 for o in nuevo.values() if o['available'])}")

perdidos = sorted(set(viejo) - set(nuevo))
nuevos = sorted(set(nuevo) - set(viejo))
print(f"perdidos={len(perdidos)}  nuevos={len(nuevos)}")

if perdidos:
    print("\n--- perdidos, con su categoria ---")
    for pid in perdidos[:15]:
        o = viejo[pid]
        cats = (o.get("cats") or [[""]])[0]
        print(f"  {pid:10} {str(o.get('name'))[:44]:44} precio={o.get('price')} cats={cats[0] if cats else ''}")
