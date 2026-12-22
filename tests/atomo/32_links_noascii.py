import json, re
f = r"D:\Escritorio\Workstation\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl"
prods = [json.loads(l) for l in open(f, encoding="utf-8")]

no_ascii = [p for p in prods if any(ord(ch) > 127 for ch in p["link"])]
print(f"links con caracteres no-ASCII: {len(no_ascii)} de {len(prods)}")
for p in no_ascii[:5]:
    print("  ", p["link"][-90:])
    print("     ean:", p["ean"])

con_espacio = [p for p in prods if " " in p["link"]]
print(f"\nlinks con espacios: {len(con_espacio)}")

# El verificador usa ses.texto(ruta) con http.client: los no-ASCII rompen.
# Cuantos de la muestra (1 de cada 20) caen en este caso
muestra = prods[::20]
rotos = [p for p in muestra if any(ord(ch) > 127 for ch in p["link"])]
print(f"en la muestra de {len(muestra)}: {len(rotos)} con link no-ASCII")
for p in rotos:
    print("  ", p["ean"], repr(p["link"][-80:]))
