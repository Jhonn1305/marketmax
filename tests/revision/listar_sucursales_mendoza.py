# -*- coding: utf-8 -*-
r"""Listar TODAS las sucursales de Mendoza con su storeId."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}

# Se recorren varios CP de Mendoza para juntar todas las sucursales.
CPS = ["5500", "5501", "5503", "5505", "5507", "5509", "5511", "5513",
       "5515", "5517", "5519", "5521", "5523", "5525", "5527", "5529",
       "5531", "5533", "5535", "5537", "5539", "5541", "5543", "5545",
       "5547", "5549", "5551", "5553", "5555", "5557", "5559", "5560",
       "5561", "5563", "5565", "5567", "5569", "5570", "5571", "5573",
       "5575", "5577", "5579", "5580", "5581", "5583", "5585", "5587",
       "5589", "5590", "5591", "5593", "5595", "5597", "5599", "5600"]


def sellers_de(cp):
    url = ("https://www.vea.com.ar/api/checkout/pub/regions"
           f"?country=ARG&postalCode={cp}&sc=34")
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=25)
        d = json.loads(r.read())
    except Exception:
        return set()
    lista = d if isinstance(d, list) else [d]
    out = set()
    for reg in lista:
        for s in reg.get("sellers") or []:
            sid = s.get("id") or ""
            if sid.startswith("jumboargentina"):
                out.add(sid)
    return out


todos = set()
for cp in CPS:
    s = sellers_de(cp)
    if s:
        nuevos = s - todos
        if nuevos:
            print(f"  CP {cp}: +{len(nuevos)} nuevas")
        todos |= s

print()
print(f"TOTAL sellers distintos: {len(todos)}")
print()

# Filtrar los de Mendoza por las palabras de los nombres que paso el usuario
PISTAS = ["sarmiento", "pasodelosandes", "panamericana", "alvear", "godoycruz",
          "america", "sanmartin", "peritomoreno", "guaymallen", "molina",
          "lamadrid", "dorrego", "plazashopping", "tomasgodoycruz", "jorgea",
          "calle897", "labarraca", "independencia", "lisandromoyano",
          "sanmiguel", "lavalle", "rivadavia", "lujandecuyo", "maipu",
          "urquiza", "malargue", "patricias", "rodeodelacruz", "sancarlos",
          "sanlorenzo", "sanrafael", "libertador", "mitre", "trapero",
          "tunuyan", "tupungato", "dalvian", "barracamall"]

mendoza = sorted(s for s in todos if any(p in s.lower() for p in PISTAS))
print(f"=== CANDIDATAS DE MENDOZA: {len(mendoza)} ===")
for s in mendoza:
    print(f"   {s}")

print()
print("=== TODAS (por si alguna no matcheo) ===")
for s in sorted(todos):
    marca = " *" if s in mendoza else ""
    print(f"   {s}{marca}")

with open("D:/Escritorio/MARKETMAX/tests/revision/_sellers.json", "w",
          encoding="utf-8") as f:
    json.dump({"todos": sorted(todos), "mendoza": mendoza}, f, indent=1)
