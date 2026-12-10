# -*- coding: utf-8 -*-
r"""Corregir las localidades de Carrefour usando el CP (mas confiable que city)."""
import json

CP_A_LOCALIDAD = {
    "5500": "Mendoza Capital",
    "5501": "Godoy Cruz",
    "5502": "Mendoza Capital",      # Rivadavia 57 está en capital
    "5504": "Godoy Cruz",           # Tiburcio Benegas
    "5505": "Luján de Cuyo",
    "5507": "Luján de Cuyo",
    "5515": "Maipú",
    "5521": "Guaymallén",           # Bandera de los Andes
    "5533": "Mendoza Capital",      # Sarmiento 119
    "5547": "Las Heras",            # Paso de los Andes 2212
    "5550": "Guaymallén",           # Av. Colón / Zapata
    "5570": "Maipú",                # Balcarce 141 / Ozamis sur
    "5561": "Tupungato",
}

# Para los que no tienen CP, inferir por la dirección
DIR_A_LOCALIDAD = {
    "Av. Las Heras 306": "Mendoza Capital",
    "Las Heras 798": "Mendoza Capital",
    "San Martin 169": "Mendoza Capital",
    "Av. Acceso Este Lateral Sur": "Guaymallén",
}

d = json.load(open("D:/Escritorio/MARKETMAX/sucursales.json", encoding="utf-8"))

from collections import Counter  # noqa: E402
ahora = Counter()
sin_resolver = []
for s in d["carrefour"]["sucursales"]:
    cp = str(s.get("cp") or "").replace("M", "")
    dir_ = s.get("direccion") or ""
    loc = CP_A_LOCALIDAD.get(cp) or DIR_A_LOCALIDAD.get(dir_)
    if not loc:
        # Ultimo recurso: usar lo que diga el CMS, o Capital
        loc = s.get("localidad") or "Mendoza Capital"
        sin_resolver.append(dir_)
    s["localidad"] = loc
    ahora[loc] += 1

json.dump(d, open("D:/Escritorio/MARKETMAX/sucursales.json", "w",
                  encoding="utf-8"), ensure_ascii=False, indent=1)

print("=== Carrefour por localidad (corregido con CP) ===")
for k, v in ahora.most_common():
    print(f"   {v:>3}  {k}")
print()
if sin_resolver:
    print(f"sin CP ni direccion conocida ({len(sin_resolver)}):")
    for x in sin_resolver:
        print(f"   {x}")

print()
print("=== RESUMEN: sucursales por localidad (los 5 supers) ===")
carr = Counter(s["localidad"] for s in d["carrefour"]["sucursales"])
atomo = Counter(s["localidad"] for s in d["atomo"]["sucursales"])
jumbo = Counter(s["localidad"] for s in d["jumbo"]["sucursales"])
coto = Counter(s["localidad"] for s in d["coto"]["sucursales"])

print(f"{'LOCALIDAD':20} {'VEA':>12} {'CARR':>5} {'JUMBO':>6} {'COTO':>5} {'ATOMO':>6}")
print("-" * 62)
for loc in d["localidades"]:
    zona = d["vea"]["por_localidad"].get(loc, {}).get("zona", "-")
    nvea = len(d["vea"]["zonas"].get(zona, {}).get("puntos", [])) if zona in d["vea"]["zonas"] else 0
    print(f"{loc:20} {nvea:>5} pts   {carr.get(loc,0):>5} "
          f"{jumbo.get(loc,0):>6} {coto.get(loc,0):>5} {atomo.get(loc,0):>6}")
