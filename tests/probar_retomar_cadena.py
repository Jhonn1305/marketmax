"""Prueba de --retomar con el diagnóstico REAL de la corrida #15."""
import json
import sys
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
sys.path.insert(0, str(BASE / "utils"))
import cadena  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


plan = [cadena.Etapa(*e) for e in cadena.ETAPAS]
print("etapas:", [e.nombre for e in plan])

print("\n=== sin diagnóstico (primera del día) ===")
a, s, m = cadena.plan_de_retomada(plan, None)
print("  ", m)
check("corre todo", len(a) == len(plan) and not s, f"{len(a)}/{len(plan)}")

print("\n=== con el diagnóstico de la corrida #15 ===")
diag = json.loads((BASE / "logs" / "cadena_20261213_230624.json").read_text(encoding="utf-8"))
estados = {e["nombre"]: e["ok"] for e in diag["etapas"]}
print("  estados:", estados)

a, s, m = cadena.plan_de_retomada(plan, diag)
nombres_a = [e.nombre for e in a]
nombres_s = [e.nombre for e in s]
print("  a correr :", nombres_a)
print("  se saltea:", nombres_s)

check("atomo (que falló) SE CORRE", "atomo" in nombres_a, str(nombres_a))
check("carga SE CORRE (tiene que releer los catálogos)", "carga" in nombres_a)
check("informe SE CORRE", "informe" in nombres_a)
check("vea_catalogo (que salió OK) NO se repite",
      "vea_catalogo" in nombres_s, str(nombres_s))
check("coto NO se repite", "coto" in nombres_s, str(nombres_s))
check("jumbo NO se repite", "jumbo_catalogo" in nombres_s, str(nombres_s))
check("carrefour NO se repite", "carrefour" in nombres_s, str(nombres_s))

print("\n=== si fallaron DOS supers ===")
diag2 = json.loads(json.dumps(diag))
for e in diag2["etapas"]:
    if e["nombre"] in ("atomo", "jumbo_catalogo"):
        e["ok"] = False
a2, s2, _ = cadena.plan_de_retomada(plan, diag2)
n2a = [e.nombre for e in a2]
print("  a correr:", n2a)
check("se retoman los dos que fallaron",
      "atomo" in n2a and "jumbo_catalogo" in n2a, str(n2a))
check("y no se repite lo que estaba bien",
      "vea_catalogo" not in n2a and "coto" not in n2a, str(n2a))

print("\n=== plan vacío si TODO salió bien ===")
diag3 = json.loads(json.dumps(diag))
for e in diag3["etapas"]:
    e["ok"] = True
a3, s3, _ = cadena.plan_de_retomada(plan, diag3)
print("  a correr:", [e.nombre for e in a3])
# `visor` también se repite siempre: regenera el HTML con la base del día, así
# que saltearlo dejaría el visor con los datos de ayer.
check("sólo las derivadas de la carga",
      sorted(e.nombre for e in a3) == ["carga", "informe", "visor"],
      str([e.nombre for e in a3]))

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
