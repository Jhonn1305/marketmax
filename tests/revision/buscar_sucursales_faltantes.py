# -*- coding: utf-8 -*-
r"""¿Por que la web muestra ~36 sucursales de Mendoza y la API solo 8?

Las demas pueden existir pero con OTRO formato de id, o ser pickup points en vez
de sellers. Probar variantes del nombre de cada sucursal del usuario.
"""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OBJ = "23210317001"
REF = 6790.0   # precio de Mendoza

# Nombres de sucursal que paso el usuario -> posibles slugs de storeId
SOSPECHAS = {
    "Barrio Dalvian": ["v546bdalvian", "v546dalvian", "v547dalvian"],
    "Capital Paso de los Andes 82": ["v171sarmientoyalen"],
    "Capital R Panamericana 2675": ["v172panamericana", "v173panamericana"],
    "Godoy Cruz 3868": ["v174godoycruz", "v175godoycruz"],
    "Godoy Cruz America 2780": ["v176america", "v177america"],
    "Godoy Cruz Av San Martin Sur 698": ["v178sanmartinsur"],
    "Godoy Cruz Paso de los Andes 850": ["v179pasodelosandes"],
    "Godoy Cruz Perito Moreno 1481": ["v180peritomoreno"],
    "Godoy Cruz Sarmiento 998": ["v181sarmiento998", "v171sarmientoyalen"],
    "Guaymallen Godoy Cruz 1150": ["v182guaymallen"],
    "Guaymallen Ignacio Molina": ["v183molina"],
    "Guaymallen Lamadrid 300": ["v186lamadrid"],
    "Guaymallen Plaza Shopping": ["v187plazashopping"],
    "Guaymallen Tomas Godoy Cruz": ["v188tomasgodoycruz"],
    "Jorge A Calle 897": ["v189jorgea", "v190calle897"],
    "La Barraca Mall": ["v192labarraca"],
    "Las Heras Independencia y Chacabuco": ["v193independencia"],
    "Las Heras Lisandro Moyano 302": ["v195lisandromoyano"],
    "Las Heras San Miguel 1650": ["v196sanmiguel1650"],
    "Lavalle 942 Rivadavia": ["v197lavalle942"],
    "Lujan de Cuyo": ["v162lujan", "v198lujandecuyo"],
    "Maipu": ["v199maipu"],
    "Maipu Urquiza 3620": ["v200urquiza"],
    "Malargue": ["v914malargue"],
    "Patricias Mendocinas 1730": ["v201patricias"],
    "Rodeo de la Cruz": ["v202rodeodelacruz"],
    "San Carlos": ["v548sancarlos"],
    "San Lorenzo y 9 de Julio": ["v203sanlorenzo"],
    "San Rafael": ["v204sanrafael"],
    "San Rafael Av Libertador 755": ["v205libertador755"],
    "San Rafael Bartolome Mitre 890": ["v206mitre890"],
    "Trapero Sosa 15": ["v207traperososa"],
    "Tunuyan": ["v208tunuyan"],
    "Tupungato": ["v545tupungato"],
}


def precio(store):
    sid = store if store.startswith("jumboargentinav") else "jumboargentinav" + store
    rid = base64.b64encode(f"SW#{sid}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=20).read())
        if not d:
            return sid, None
        return sid, d[0]["items"][0]["sellers"][0]["commertialOffer"].get("Price")
    except Exception:
        return sid, None


# Juntar todos los candidatos
candidatos = set()
for nombre, posibles in SOSPECHAS.items():
    for p in posibles:
        candidatos.add(p if p.startswith("jumboargentinav") else "jumboargentinav" + p)

print(f"probando {len(candidatos)} ids posibles...")
encontrados = {}
with ThreadPoolExecutor(max_workers=10) as ex:
    for sid, p in ex.map(precio, sorted(candidatos)):
        if p is not None and abs(p - REF) < 1:
            encontrados[sid] = p

print()
print(f"=== IDs que dan el precio de Mendoza ({len(encontrados)}) ===")
for s in sorted(encontrados):
    print(f"   {s}")

print()
print("=== conclusion ===")
print(f"   la web muestra ~36 sucursales de Mendoza")
print(f"   con precio de Mendoza respondieron: {len(encontrados)}")
print("   El resto de los slugs inventados no existe: no se pueden adivinar.")
