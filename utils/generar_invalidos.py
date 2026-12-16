"""generar_invalidos.py — arma "Revisar productos invalidos MarketMax.html".

POR QUÉ EXISTE (sección 59)
  El visor que había era una foto del 4/12 hecha por `150_tres_senales.py`, un
  script que ya no está en el repo. Sin generador, la herramienta quedó con
  datos viejos para siempre. Esto la reconstruye con lo que hay en la base HOY.

QUÉ MUESTRA
  Productos que la página podría estar escondiendo sin motivo, agrupados por la
  señal que los marcó, para revisarlos de a uno:

    - "Nombres distintos entre supers": puede ser un EAN cruzado (dos productos
      metidos en el mismo código) o simplemente que cada cadena lo nombra a su
      manera. Se revisa mirando la ficha.
    - "Ya no existe en VEA": lo teníamos y desapareció del catálogo.
    - "Diferencia extrema": el mismo EAN vale 6x más en un súper que en otro.

  NO inventa señales: usa `products.quarantine_reason`, que es lo que ya calcula
  `load.py`. Si mañana aparecen señales nuevas, salen solas.

USO
    python utils/generar_invalidos.py
    python utils/generar_invalidos.py --salida "D:\\Escritorio\\...\\x.html"
"""
import argparse
import html
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
# DONDE SE ESCRIBE (seccion 71).
#
# ANTES era `D:\Escritorio\Herramientas Marketmax\...`: un path de Windows
# fijo. En Actions (Linux) `Path(r"D:\...")` NO es un path absoluto: es un
# nombre de archivo RELATIVO valido, con backslashes y dos puntos adentro. El
# visor lo creaba en la raiz del repo, `git add -A` lo commiteaba, y el repo
# quedaba con un archivo llamado `D:\Escritorio\...` que en Windows NINGUN
# git puede escribir -> el pull de la PC se caia ("invalid path"). Paso el
# 16/12 y se limpio a mano (commit 5e47741).
#
# Ahora:
#   - En la PC: la misma carpeta de siempre (Herramientas Marketmax).
#   - En Actions/Linux: `dist/revisar/` dentro del repo (dist/ esta
#     gitignoreado, asi que no ensucia el commit).
# Se puede forzar otra con --salida.
if BASE.drive:                      # Windows
    SALIDA = (Path(r"D:\Escritorio\Herramientas Marketmax")
              / "Revisar productos invalidos MarketMax.html")
else:                               # runner de GitHub Actions (Linux)
    SALIDA = BASE / "dist" / "revisar" / "Revisar productos invalidos MarketMax.html"

# Cómo se agrupa cada motivo de la base. El orden es el de importancia: arriba
# lo que más puede estar escondiendo un producto que sí se puede comprar.
GRUPOS = [
    ("nombres", "Los nombres no coinciden entre súpers",
     "Puede ser un EAN cruzado (dos productos en el mismo código) o que cada "
     "cadena lo nombre distinto. Si la ficha corresponde al nombre, está bien.",
     lambda r: r.startswith("Sin confirmar")),
    ("desaparecidos", "Ya no está en el súper",
     "Estaba en el catálogo y desapareció. Puede ser una baja real o un corte "
     "del scraper ese día.",
     lambda r: r.startswith("Flag: ya no existe")),
    ("extrema", "Diferencia de precio extrema (6x o más)",
     "El mismo código vale 6 veces más en un súper que en otro. Suele ser un "
     "error de EAN o de unidad (por kg contra por unidad).",
     lambda r: r.startswith("Diferencia extrema")),
    ("irrisorio", "Precio irrisorio",
     "Menos de $100. Casi siempre es el precio por gramo o un error del sitio.",
     lambda r: r.startswith("Precio") and "irrisorio" in r),
    ("sin-stock-vea", "VEA lo marca sin stock pero tiene precio",
     "VEA no lo da como disponible. Revisar si la ficha lo deja comprar.",
     lambda r: r.startswith("Flag: sin stock en VEA") or r.startswith("Flag: VEA $")),
    ("sin-stock", "Sin stock en ningún súper",
     "Es la señal más débil: puede simplemente estar agotado hoy. Va al final "
     "porque es la que menos esconde un producto comprable.",
     lambda r: r == "Sin stock en ningún súper"),
]


def juntar(con):
    """{grupo: [(ean, nombre, motivo, precio_menor), ...]}"""
    # Productos escondidos que ya se revisaron con este MISMO precio: no se
    # vuelven a mostrar (sección 60). Si el precio cambió, sí: algo pasó con
    # ese producto y hay que mirarlo de nuevo.
    try:
        ya = {r[0]: r[1] for r in con.execute(
            "SELECT ean, precio FROM revisado_precio")}
    except sqlite3.Error:
        ya = {}
    filas = con.execute("""
        SELECT p.ean, p.name, p.quarantine_reason,
               (SELECT MIN(sp.price) FROM store_prices sp
                WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price > 0)
        FROM products p
        WHERE p.quarantine = 1 AND p.quarantine_reason IS NOT NULL
        ORDER BY p.name
    """).fetchall()
    salida = {g[0]: [] for g in GRUPOS}
    otros = []
    repetidos = 0
    for ean, nombre, motivo, precio in filas:
        if ean in ya and ya[ean] == precio:
            repetidos += 1
            continue
        motivo = (motivo or "").strip()
        for gid, _t, _d, test in GRUPOS:
            if test(motivo):
                salida[gid].append((ean, nombre or "(sin nombre)", motivo, precio))
                break
        else:
            otros.append((ean, nombre or "(sin nombre)", motivo, precio))
    print(f"  (se saltearon {repetidos} ya revisados con el mismo precio)")
    return salida, otros, len(filas) - repetidos


def bloque(gid, titulo, ayuda, items, color):
    if not items:
        return ""
    # Las comillas del onclick van con `chr(39)` para no pelear con los escapes
    # de la f-string (en Python < 3.12 no se pueden anidar las mismas comillas).
    q = chr(39)
    botones = (f'<span class="marcas">'
               f'<button class="ok" data-m="ok" onclick="marcar(this,{q}ok{q})">'
               f'\u2713</button>'
               f'<button class="mal" data-m="mal" onclick="marcar(this,{q}mal{q})">'
               f'\u2717</button></span>')
    lis = []
    for ean, nombre, motivo, precio in items:
        # En el grupo de nombres el botón dice si es el MISMO producto: es la
        # pregunta que de verdad hay que responder (sección 60). Se guarda en
        # `ean_revisados` para que load.py no lo vuelva a marcar.
        extra = (f'<button class="mismo" data-m="mismo" '
                 f'onclick="marcar(this,{q}mismo{q})">Es el mismo</button>'
                 if gid == "nombres" else '')
        lis.append(
            f'<li class="prod" data-ean="{html.escape(str(ean))}"'
            f' data-precio="{precio if precio else chr(0)}">'
            f'<span class="nom">{html.escape(nombre)}</span>'
            f'<span class="det">{html.escape(motivo)}'
            + (f' \u00b7 ${precio:,.0f}' if precio else '') +
            f'</span>{extra}{botones}</li>')
    return (f'<div class="panel" data-grupo="{gid}">'
            f'<h3 style="border-left:5px solid {color};padding-left:10px">'
            f'{html.escape(titulo)} '
            f'<span class="por">{len(items)} en total</span></h3>'
            f'<p>{html.escape(ayuda)}</p><ul>{"".join(lis)}</ul></div>')


def generar(salida=SALIDA):
    if not DB.exists():
        sys.exit(f"no existe {DB}")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    grupos, otros, total = juntar(con)
    con.close()
    if not total:
        sys.exit("no hay productos marcados: nada que generar")

    COLORES = {"nombres": "#7c3aed", "desaparecidos": "#b91c1c",
               "extrema": "#c2410c", "irrisorio": "#0369a1",
               "sin-stock-vea": "#a16207", "sin-stock": "#4b5563"}
    paneles = "".join(
        bloque(gid, titulo, ayuda, grupos[gid], COLORES.get(gid, "#666"))
        for gid, titulo, ayuda, _t in GRUPOS)
    if otros:
        paneles += bloque("otros", "Otras señales", "Motivos que no están en la "
                          "lista de arriba.", otros, "#666")

    ahora = datetime.now().strftime("%d/%m/%Y %H:%M")
    doc = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Productos inválidos — MarketMax</title>
<style>
 body{{font:14px system-ui,"Segoe UI",sans-serif;margin:0;padding:20px 24px;background:#f4f5f7;color:#1b1b1b}}
 h1{{font-size:20px;margin:0 0 4px}}
 .sub{{color:#666;font-size:13px;margin-bottom:16px;max-width:900px}}
 .panel{{background:#fff;border:1px solid #e3e5e8;border-radius:8px;padding:14px 18px;margin-bottom:14px}}
 .panel h3{{font-size:15px;margin:0 0 4px}}
 .por{{color:#888;font-weight:400;font-size:12px}}
 .panel p{{color:#555;font-size:12px;margin:0 0 10px;max-width:800px}}
 ul{{list-style:none;margin:0;padding:0}}
 .prod{{display:flex;align-items:center;gap:10px;padding:5px 0;border-top:1px solid #f0f1f3}}
 .prod .nom{{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
 .prod .det{{color:#888;font-size:11px;white-space:nowrap}}
 .marcas button{{border:1px solid #ddd;background:#fff;border-radius:4px;
   cursor:pointer;width:26px;height:24px;font-size:13px}}
 .maras button:hover{{background:#f0f0f0}}
 .ok.sel{{background:#eaf7ee;border-color:#6bc48b;color:#0a6630;font-weight:bold}}
 .mal.sel{{background:#fdecec;border-color:#e08b8b;color:#a02020;font-weight:bold}}
 .mismo{{border:1px solid #bbb;background:#fff;border-radius:4px;cursor:pointer;
   font-size:11px;padding:2px 8px;margin-left:6px}}
 .mismo.sel{{background:#e8f0fe;border-color:#6a9fd8;color:#0b3d91;font-weight:bold}}
 #barra{{position:sticky;top:0;background:#f4f5f7;padding:8px 0 12px;z-index:5}}
 #barra button{{background:#0057a0;color:#fff;border:0;border-radius:5px;
   padding:8px 14px;cursor:pointer;font-size:13px}}
</style></head><body>
<h1>Productos inválidos — MarketMax</h1>
<div class="sub">
  Generado el <b>{ahora}</b> · {total:,} productos marcados · fuente: la base
  (<code>products.quarantine_reason</code>).<br>
  <b>Qué hacer:</b> abrí la ficha de cada producto. Si <b>se puede comprar</b>,
  apretá <b>✗</b>: lo estamos escondiendo sin motivo. Si está bien escondido,
  <b>✓</b>. Al final, <b>Generar reporte</b> descarga los marcados.
</div>
<div id="barra"><button onclick="reporte()">Generar reporte</button>
  <span id="cuenta" style="color:#666;font-size:12px;margin-left:10px"></span></div>
{paneles}
<script>
const marcas = JSON.parse(localStorage.getItem('mm_invalidos') || '{{}}');
function pinta(){{
  document.querySelectorAll('.prod').forEach(li=>{{
    const m = marcas[li.dataset.ean];
    li.querySelectorAll('.marcas button, .mismo').forEach(b=>b.classList.remove('sel'));
    if(m) li.querySelector('[data-m="'+m+'"]')?.classList.add('sel');
  }});
  const t = Object.keys(marcas).length;
  document.getElementById('cuenta').textContent = t ? t + ' marcado(s)' : '';
}}
function marcar(btn, m){{
  const li = btn.closest('.prod'), ean = li.dataset.ean;
  if(marcas[ean] === m) delete marcas[ean]; else marcas[ean] = m;
  localStorage.setItem('mm_invalidos', JSON.stringify(marcas));
  pinta();
}}
// Exporta los veredictos que load.py puede aplicar (sección 60).
//   mismo  -> ean_revisados.veredicto = 'igual'    (no se vuelve a marcar)
//   mal    -> ean_revisados.veredicto = 'distinto' (EAN cruzado confirmado)
//   ok     -> no toca la base: es "está bien escondido", se queda en el navegador
function reporte(){{
  const filas = Object.entries(marcas)
    .filter(([ean, m]) => m === 'mismo' || m === 'mal')
    .map(([ean, m]) => {{
      const li = document.querySelector('.prod[data-ean="' + ean + '"]');
      const pr = li ? li.dataset.precio : '';
      return ean + ',' + (m === 'mismo' ? 'igual' : 'distinto') + ',' +
             (pr && pr !== '\\0' ? pr : '');
    }});
  const txt = 'ean,veredicto,precio\\n' + filas.join('\\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([txt], {{type:'text/csv'}}));
  a.download = 'ean-revisados.csv';
  a.click();
}}
pinta();
</script>
</body></html>"""

    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(doc, encoding="utf-8")
    print(f"[OK] {total:,} productos marcados -> {salida}")
    for gid, titulo, _a, _t in GRUPOS:
        if grupos[gid]:
            print(f"     {len(grupos[gid]):6,}  {titulo}")
    if otros:
        print(f"     {len(otros):6,}  otras señales")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args()
    return generar(a.salida)


if __name__ == "__main__":
    sys.exit(main())
