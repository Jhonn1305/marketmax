# -*- coding: utf-8 -*-
r"""Armar sucursales.json con las localidades de Mendoza.

Junta:
  - VEA: 7 zonas con sus 29 puntos (de _mapa_zonas.json)
  - Carrefour: 37 sucursales con CP y coordenadas (del CMS)
  - Jumbo: 2 puntos (simulacion)
  - COTO: 1 sucursal (dato del usuario)
  - Atomo: del PDF (nombre + direccion + ciudad)

Y agrupa por LOCALIDAD: el usuario elige Godoy Cruz y ve las sucursales de los 5.
"""
import json
import re

RAIZ = "D:/Escritorio/MARKETMAX/tests/revision"

# ---------- VEA ----------
vea_mapa = json.load(open(f"{RAIZ}/_mapa_zonas.json", encoding="utf-8"))

# ---------- Carrefour ----------
carr = json.load(open(f"{RAIZ}/_carrefour_cms.json", encoding="utf-8"))


def carrefour_mendoza():
    out = []
    for s in carr:
        texto = " ".join(str(v) for v in s.values() if v).lower()
        if "mendoza" not in texto:
            continue
        out.append({
            "id": s.get("storeCode"),
            "nombre": s.get("businessName"),
            "tipo": s.get("labels"),
            "direccion": s.get("addressLineOne"),
            "localidad": s.get("locality"),
            "cp": s.get("postalCode"),
            "lat": s.get("latitude"),
            "lon": s.get("longitude"),
            "telefono": s.get("primaryPhone"),
        })
    return out


# ---------- Atomo (del PDF) ----------
# (sucursal, direccion, ciudad_del_pdf)
ATOMO_RAW = [
    ("AMIGORENA", "Amigorena 26", "Ciudad"), ("DOVIR", "Lavalle 255", "Ciudad"),
    ("JUAN B. JUSTO", "Juan B. Justo 395", "Ciudad"),
    ("PERÚ", "Perú 3022", "Ciudad"), ("SOMECA", "Paraguay 2532", "Ciudad"),
    ("CERVANTES", "Cervantes 1557", "Godoy Cruz"),
    ("NUEVO COVIMET", "Sarmiento 2181", "Godoy Cruz"),
    ("ESTANZUELA", "Juan Egea", "Godoy Cruz"),
    ("JARDIN SERRANO", "Villa Mercedes 886", "Godoy Cruz"),
    ("NUEVO MARINI", "Rivadavia 1653", "Godoy Cruz"),
    ("PERITO MORENO", "Perito Moreno 1016", "Godoy Cruz"),
    ("SPORTMAN", "Paso de los Andes 1634", "Godoy Cruz"),
    ("CASTELLI", "Castelli 170", "Godoy Cruz"),
    ("BUENA NUEVA", "Godoy Cruz 6470", "Villanueva"),
    ("CANO", "Godoy Cruz 535", "San José"),
    ("CAPILLA DEL ROSARIO", "Amigorena 6893", "Villanueva"),
    ("CORREA SAA", "B. Matienza 1481", "San José"),
    ("DON BOSCO", "Cervantes 1585", "San José"),
    ("EL CISNE", "Elpidio González 2890", "Guaymallén"),
    ("ELPIDIO GONZALEZ", "Elpidio González esq. Urquiza", "Jesús Nazareno"),
    ("UNIMEV", "Pedro Vargas S/N", "Guaymallén"),
    ("CORRALITOS", "Severo del Castillo 5723", "Guaymallén"),
    ("AVELLANEDA", "Capilla de Nieve 4056", "Guaymallén"),
    ("BOWEN", "Sarmiento Norte 105", "Bowen"),
    ("ALVEAR MOTOR", "Av. Alvear Oeste 720", "Gral. Alvear"),
    ("FATIMA", "Alem Norte 358", "Gral. Alvear"),
    ("GENERAL ALVEAR", "San Rafael 293", "Gral. Alvear"),
    ("CENTRAL", "San Martín 2430", "Las Heras"),
    ("RAIZ", "Dr. Pose 120", "Las Heras"),
    ("ROTONDA", "Boulogne Sur Mer 740", "Las Heras"),
    ("USPALLATA", "Ruta Nacional 7 1747", "Las Heras"),
    ("ALGARROBAL", "Quintana 80", "Las Heras"),
    ("BOSQUE", "Perú 202", "Las Heras"),
    ("FRIMI 2", "San Martín 241", "Las Heras"),
    ("INDEPENDENCIA", "Independencia 2368", "Las Heras"),
    ("LISANDRO MOYANO", "Lisandro Moyano 528", "Las Heras"),
    ("MARTIN FIERRO", "Martin Fierro 906", "Las Heras"),
    ("CARRODILLA", "Rodríguez 122", "Luján de Cuyo"),
    ("ESTACIÓN", "Sargento Cabral & Siria", "Luján de Cuyo"),
    ("LUJAN", "Roque Saenz Peña 748", "Luján de Cuyo"),
    ("PERDRIEL", "RP15, 2913", "Perdriel"),
    ("UGARTECHE", "RP16 & RN40", "Luján de Cuyo"),
    ("VISTALBA", "Roque Saenz Peña 1990", "Luján de Cuyo"),
    ("BELTRAN", "M. Moreno 450", "Beltrán"),
    ("GIOL", "Lavalle 270", "Maipú"),
    ("LUZURIAGA", "9 de Julio S/N", "Maipú"),
    ("RODEO DEL MEDIO", "Ruta Prov. 50 S/N", "Rodeo del Medio"),
    ("MARROCO", "Patricias Argentinas 380", "Maipú"),
    ("TROPERO SOSA", "Tropero Sosa 441", "Maipú"),
    ("MALARGÜE", "Adrián Illesca 127", "Malargüe"),
    ("BALLOFET SUR", "Balloffet 2661", "San Rafael"),
    ("BALLOFET", "Balloffet 858", "San Rafael"),
    ("PERDIGUEZ", "Av. Mitre 1073", "San Rafael"),
    ("COMODORO PI", "Comodoro Py 407", "San Rafael"),
    ("CONSTITUCIÓN", "Emilio Mitre 559", "San Rafael"),
]

# Mapear ciudad del PDF a localidad canonica
MAPA_CIUDAD = {
    "ciudad": "Mendoza Capital", "mendoza": "Mendoza Capital",
    "godoy cruz": "Godoy Cruz", "guaymallén": "Guaymallén",
    "san josé": "Guaymallén", "villanueva": "Guaymallén",
    "jesús nazareno": "Guaymallén", "las heras": "Las Heras",
    "luján de cuyo": "Luján de Cuyo", "perdriel": "Luján de Cuyo",
    "beltran": "Maipú", "beltrán": "Maipú", "maipú": "Maipú",
    "rodeo del medio": "Maipú", "malargüe": "Malargüe",
    "san rafael": "San Rafael", "bowen": "General Alvear",
    "gral. alvear": "General Alvear",
}


def norm_localidad(t):
    k = str(t or "").strip().lower()
    return MAPA_CIUDAD.get(k, str(t or "").strip().title() or "Mendoza Capital")


# ---------- Jumbo ----------
jumbo_puntos = [
    {"nombre": "Jumbo Chacras", "direccion": "San Martín 6279", "localidad": "Luján de Cuyo"},
    {"nombre": "Jumbo Godoy Cruz", "direccion": "Gral. Balcarce 897", "localidad": "Godoy Cruz"},
]

# ---------- COTO ----------
coto_sucursales = [{
    "id": "209",
    "nombre": "Centro Comercial Mendoza",
    "direccion": "Av. Perú y Carlos Pellegrini",
    "localidad": "Mendoza Capital",
    "tipo": "HIPER",
    "telefono": "0261 464-1200",
    "pickup": True,
}]

# ---------- Armar VEA por localidad ----------
VEA_LOCALIDADES = {
    "Mendoza Capital": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "Godoy Cruz": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "Guaymallén": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "Las Heras": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "Luján de Cuyo": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "Maipú": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "San Rafael": "San Rafael",
    "Tunuyán": "Tunuyán",
    "Tupungato": "Tupungato",
    "San Carlos": "San Carlos",
    "General Alvear": "General Alvear",
    "Malargüe": "Malargüe",
}

salida = {
    "_nota": ("Sucursales por LOCALIDAD. `vea.filtra_precio` es true porque sus "
              "zonas tienen precios distintos; en los otros supers el precio es "
              "el mismo en todas las sucursales, asi que solo sirven para "
              "mostrar donde retirar."),
    "localidades": sorted(VEA_LOCALIDADES),
    "vea": {
        "filtra_precio": True,
        "zonas": vea_mapa,
        "por_localidad": {
            loc: {"zona": zona}
            for loc, zona in VEA_LOCALIDADES.items()
        },
    },
    "carrefour": {"filtra_precio": False, "sucursales": carrefour_mendoza()},
    "jumbo": {"filtra_precio": False, "sucursales": jumbo_puntos},
    "coto": {"filtra_precio": False, "sucursales": coto_sucursales},
    "atomo": {"filtra_precio": False, "sucursales": [
        {"nombre": n, "direccion": d, "localidad": norm_localidad(l)}
        for n, d, l in ATOMO_RAW
    ]},
}

# Normalizar localidades de Carrefour
for s in salida["carrefour"]["sucursales"]:
    s["localidad"] = norm_localidad(s.get("localidad"))

json.dump(salida, open("D:/Escritorio/MARKETMAX/sucursales.json", "w",
                       encoding="utf-8"), ensure_ascii=False, indent=1)

print("=== sucursales.json escrito ===")
print(f"  localidades: {len(salida['localidades'])}")
print(f"  VEA zonas:   {len(salida['vea']['zonas'])}")
print(f"  Carrefour:   {len(salida['carrefour']['sucursales'])}")
print(f"  Jumbo:       {len(salida['jumbo']['sucursales'])}")
print(f"  COTO:        {len(salida['coto']['sucursales'])}")
print(f"  Atomo:       {len(salida['atomo']['sucursales'])}")

print()
print("=== sucursales por localidad (Carrefour + Atomo) ===")
from collections import Counter
carr_c = Counter(s["localidad"] for s in salida["carrefour"]["sucursales"])
atomo_c = Counter(s["localidad"] for s in salida["atomo"]["sucursales"])
for loc in salida["localidades"]:
    print(f"   {loc:20} Carrefour {carr_c.get(loc, 0):>3}  Atomo {atomo_c.get(loc, 0):>3}")
