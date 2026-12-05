"""Prueba directa de las funciones de informe.py (sin tocar la base).

La prueba anterior fallaba porque modificaba el sello pero la base real no
cambiaba. Aca se llaman las funciones con datos armados a mano.
"""
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\utils")
import informe  # noqa: E402

fallos = []


def chk(nombre, cond, detalle=""):
    if cond:
        print(f"  OK   {nombre}")
    else:
        print(f"  FALLA {nombre}  {detalle}")
        fallos.append(nombre)


def foto_de(con_stock_por_super, total=None):
    """Arma un `ahora` falso."""
    n = total or 30000
    return {"supers": {s: {"total": n, "con_precio": n,
                           "con_stock": con_stock_por_super.get(s, 0),
                           "con_descuento": 0, "precios": {}, "descuentos": {},
                           "stock": {}} for s in informe.SUPERS}}


print("=" * 70)
print("1) INTEGRIDAD ABSOLUTA: un super por debajo del minimo")
print("=" * 70)
bien = {"vea": 6699, "coto": 17300, "jumbo": 10985,
        "carrefour": 17769, "atomo": 3379}
chk("con los numeros reales no hay problemas",
    informe.integridad(foto_de(bien), None) == [])

roto = dict(bien)
roto["atomo"] = 10
probs = informe.integridad(foto_de(roto), None)
chk("atomo con 10 productos dispara el problema",
    len(probs) == 1 and "Átomo" in probs[0], probs)

roto2 = dict(bien)
roto2["coto"] = 500
probs2 = informe.integridad(foto_de(roto2), None)
chk("COTO con 500 dispara el problema",
    len(probs2) == 1 and "COTO" in probs2[0], probs2)

print("\n" + "=" * 70)
print("2) INTEGRIDAD RELATIVA: cae mas de la mitad contra ayer")
print("=" * 70)
antes_ok = foto_de(bien)
hoy_mitad = dict(bien)
hoy_mitad["jumbo"] = 3000        # ayer 10985 -> hoy 3000 es -73%
probs3 = informe.integridad(foto_de(hoy_mitad), antes_ok)
chk("Jumbo cayendo 73% dispara el problema",
    any("Jumbo" in p and "cayo" in p for p in probs3), probs3)

hoy_poco = dict(bien)
hoy_poco["jumbo"] = 8000         # -27%: normal, no tiene que saltar
probs4 = informe.integridad(foto_de(hoy_poco), antes_ok)
chk("Jumbo cayendo 27% NO dispara",
    len(probs4) == 0, probs4)

print("\n" + "=" * 70)
print("3) FUENTES: un super trajo menos productos que ayer")
print("=" * 70)
antes_n = foto_de(bien, total=30000)
ahora_n = foto_de(bien, total=30000)
chk("mismos totales no avisan",
    informe.revisar_fuentes(antes_n, ahora_n) == [])

ahora_vacio = foto_de(bien, total=30000)
ahora_vacio["supers"]["vea"]["total"] = 500
avisos = informe.revisar_fuentes(antes_n, ahora_vacio)
chk("VEA con 500 de 30000 avisa",
    len(avisos) == 1 and "VEA" in avisos[0], avisos)

print("\n" + "=" * 70)
print("4) PRIMERA CORRIDA: sin sello no hay que inventar cambios")
print("=" * 70)
c = informe.comparar(None, foto_de(bien))
chk("sin sello, todo en cero",
    all(not v["descuentos_nuevos"] and not v["nuevos_con_stock"]
        and v["precios_subieron"] == 0 for v in c.values()))

print("\n" + "=" * 70)
print("5) MINIMOS: coherencia con los datos reales")
print("=" * 70)
for s, minimo in informe.MINIMOS.items():
    real = bien.get(s, 0)
    chk(f"{s}: minimo {minimo:,} <= real {real:,}", minimo <= real,
        f"el minimo esta por encima de lo real!")

print()
if fallos:
    print(f"RESULTADO: {len(fallos)} prueba/s fallaron: {fallos}")
    sys.exit(1)
print("RESULTADO: todas las pruebas pasaron")
