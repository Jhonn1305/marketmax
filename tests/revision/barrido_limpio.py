# -*- coding: utf-8 -*-
r"""Barrido limpio: donde esta el Tomate Redondo respecto al filtro P:."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
OBJ = "23210315008"


def consulta(lo, hi):
    q = ["_from=0", "_to=49", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="")
          for f in ["C:3", f"P:[{lo} TO {hi}]"]]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return json.loads(r.read()), r.status
    except urllib.error.HTTPError as e:
        return None, e.code
    except Exception as e:
        return None, str(e)


def tiene_objetivo(docs):
    for d in docs:
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId" and r["Value"] == OBJ:
                    return True
    return False


print("=== barrido de 0 a 12000, de a 100 ===")
encontrado = []
for lo in range(0, 12000, 100):
    docs, st = consulta(lo, lo + 100)
    if docs is None:
        print(f"  P:[{lo} TO {lo + 100}] -> error {st}")
        continue
    if tiene_objetivo(docs):
        encontrado.append((lo, lo + 100, len(docs)))
        print(f"  P:[{lo} TO {lo + 100}] -> APARECE ({len(docs)} productos)  <<<")

print()
if encontrado:
    print(f"El Tomate Redondo aparece en {len(encontrado)} tramos:")
    for lo, hi, n in encontrado:
        print(f"   [{lo}, {hi}]")
else:
    print("No aparece en ningun tramo de 0 a 12000.")

print()
print("=== control: ¿aparece SIN el filtro P: en la primera pagina? ===")
docs, st = consulta(0, 999999)
if docs is not None:
    print(f"   P:[0 TO 999999] -> {len(docs)} productos, objetivo={tiene_objetivo(docs)}")
