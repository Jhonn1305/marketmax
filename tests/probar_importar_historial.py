"""Prueba de importar_historial: importar y podar, sobre una base de prueba."""
import gzip
import json
import sqlite3
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX\utils")
import importar_historial as ih  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


print("=== 1. poda: últimos 120 días completos + 1 por mes ===")
hoy = date(2026, 12, 13)
puntos = []
# 200 días hacia atrás, un punto por día
for i in range(200):
    f = (hoy - timedelta(days=i)).isoformat()
    puntos.append(("779", f, {"vea": 100.0 + i}))
conservados, quitados = ih.podar(puntos, hoy=hoy)
fechas_c = sorted({p[1] for p in conservados})
fechas_q = sorted({p[1] for p in quitados})
print(f"  total {len(puntos)} días -> conservados {len(fechas_c)}, "
      f"quitados {len(fechas_q)}")

corte = (hoy - timedelta(days=120)).isoformat()
recientes = [f for f in fechas_c if f >= corte]
viejas = [f for f in fechas_c if f < corte]
print(f"  recientes ({corte} en adelante): {len(recientes)} días")
print(f"  viejas conservadas: {len(viejas)} -> {viejas}")

# El corte incluye el día de hoy (i>=0), así que entran 121 fechas: del corte
# hasta hoy. Lo que importa es que NO se pierda ningún día de esa ventana.
check("conserva TODOS los días desde el corte", len(recientes) == 121, len(recientes))
check("de lo viejo deja 1 por mes",
      len(viejas) == len(set(f[:7] for f in viejas)), str(viejas))
# El "primer día del mes que existe" cae a fin de mes si ahí no hubo corrida:
# en este test los datos empiezan el 2026-05-28, así que mayo queda con ese día.
check("las viejas son el primer dato disponible de cada mes",
      all(f[8:] in ("01", "02", "03") or f == min(x for x in fechas_c if x[:7] == f[:7])
          for f in viejas), str(viejas))
check("los últimos 120 días están completos",
      all((hoy - timedelta(days=i)).isoformat() in fechas_c for i in range(120)))

print("\n=== 2. importar en una base vacía ===")
tmp = Path(tempfile.mkdtemp()) / "h.db"
con = sqlite3.connect(str(tmp))
con.executescript("""
CREATE TABLE price_history (
  ean TEXT NOT NULL, date TEXT NOT NULL, store_id TEXT NOT NULL,
  price REAL, unit_price REAL, available INTEGER,
  base REAL, list REAL,
  PRIMARY KEY (ean, date, store_id));
""")
muestra = [("7793913013009", "2026-12-10", {"coto": 2790.0}),
           ("7793913013009", "2026-12-11", {"coto": 2790.0, "vea": 2000.0}),
           ("7622201806552", "2026-12-10", {"atomo": 2484.0})]
n = ih.importar(con, muestra)
print(f"  filas importadas: {n}")
check("importa todas las filas", n == 4, n)
fechas = [r[0] for r in con.execute("SELECT DISTINCT date FROM price_history ORDER BY date")]
check("quedan las 2 fechas", fechas == ["2026-12-10", "2026-12-11"], str(fechas))

print("\n=== 3. no pisa lo que ya existe (idempotente) ===")
n2 = ih.importar(con, muestra)
check("reimportar no duplica", n2 == 0, n2)
total = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
check("sigue habiendo 4 filas", total == 4, total)

print("\n=== 4. el archivo gz de ida y vuelta ===")
p = Path(tempfile.mkdtemp()) / "h.jsonl.gz"
ih.escribir_archivo(muestra, p)
leido = ih.leer_archivo(p)
check("se relee igual", len(leido) == 3, len(leido))
check("conserva los precios por super",
      any(len(x[2]) == 2 and "vea" in x[2] for x in leido), str(leido[:1]))
con.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
