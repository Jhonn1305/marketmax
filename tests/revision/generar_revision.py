"""generar_revision.py — pagina de revision de productos INVALIDOS.

Muestra los productos que el sistema marco como "sin stock" o sospechosos, para
que una persona los abra a mano y encuentre FALSOS NEGATIVOS: productos que
nosotros escondimos pero que en realidad se pueden comprar.

Se apoya en los datos que deja `tests/revision/150_tres_senales.py` en
`db/senales_stock.json`, que guarda por EAN lo que dice cada fuente:

    api     : IsAvailable del catalogo
    carrito : cuantas unidades acepto el carrito (0 = no entro)
    ficha   : lo que se vio al abrir la pagina (null si no se abrio)

Los grupos que importan:

  1. API NO + CARRITO SI   -> el carrito lo acepto pero la API lo da por muerto.
     Es el grupo grande (4.190). Si alguno de estos SI se puede comprar, es un
     falso negativo: lo estamos escondiendo sin motivo.

  2. API SI + CARRITO NO   -> la API lo da por vivo pero el carrito no lo dejo
     entrar (192). Tambien hay que mirarlos.

  3. Sin verificacion      -> los que no tienen ficha abierta para confirmar.

Uso:
    python tests\\revision\\generar_revision.py --abrir
"""
import argparse
import html
import json
import random
import sqlite3
from datetime import datetime
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
DB = BASE / "db" / "marketmax.db"
SENALES = BASE / "db" / "senales_stock.json"
ESCRITORIO = Path(r"D:\Escritorio")
NOMBRE = "Revisar productos invalidos MarketMax.html"


def pesos(v):
    return "-" if v is None else "$" + f"{v:,.0f}".replace(",", ".")


def cargar_senales():
    """Lista de senales por producto, ya cruzada con la base.

    El archivo tiene la forma {"fecha":..., "total":..., "items":[...]}.
    Si no existe, se arma lo minimo desde la base: los productos que tienen
    precio pero estan sin stock.
    """
    if SENALES.exists():
        try:
            d = json.loads(SENALES.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                return d["items"]
            if isinstance(d, list):
                return d
        except (ValueError, OSError):
            pass
    return None


def desde_base():
    """Sin senales guardadas: todo lo que esta sin stock, como candidato."""
    con = sqlite3.connect(DB)
    filas = con.execute("""
        SELECT p.ean, p.name, sp.link, sp.price, sp.discount
        FROM products p JOIN store_prices sp ON sp.ean = p.ean
        WHERE sp.store_id = 'carrefour' AND p.quarantine = 0
          AND p.name != 'Sin nombre'
          AND (sp.available = 0 OR sp.price IS NULL)
    """).fetchall()
    con.close()
    return [{"ean": e, "name": n, "link": l, "price": p, "discount": d,
             "api": None, "carrito": None, "ficha": None}
            for e, n, l, p, d in filas]


def clasificar(s):
    """Grupo al que pertenece una senal."""
    a, c = s.get("api"), s.get("carrito")
    if a is None or c is None:
        return "sin_datos"
    ca = c > 0
    if not a and ca:
        return "api_no_carrito_si"
    if a and not ca:
        return "api_si_carrito_no"
    if not a and not ca:
        return "los_dos_no"
    return "los_dos_si"


GRUPOS = {
    "api_no_carrito_si": (
        "API dice SIN STOCK, el carrito lo aceptó",
        "Los más importantes: el carrito los dejó agregar, así que pueden ser "
        "falsos negativos. Si la ficha del súper los deja comprar, están mal "
        "escondidos.",
        "#c2410c"),
    "api_si_carrito_no": (
        "API dice CON STOCK, el carrito no lo aceptó",
        "La API los da por vivos pero el carrito los rechazó. Revisar si "
        "realmente se pueden comprar.",
        "#0369a1"),
    "sin_datos": (
        "Sin datos de comparación",
        "No se pudo consultar una de las dos fuentes. Revisar a mano.",
        "#6b7280"),
}

CSS = """
  body { font: 14px system-ui, "Segoe UI", sans-serif; margin: 0;
         padding: 22px 26px 90px; background: #f4f5f7; color: #1b1b1b; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { color: #666; margin-bottom: 16px; font-size: 13px; line-height: 1.6; }
  .sub b { color: #111; }
  .panel { background: #fff; border-radius: 8px; padding: 14px 18px;
           margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.12); }
  .panel h3 { margin: 0 0 4px; font-size: 15px; display: flex; align-items: center;
              gap: 10px; }
  .panel .por { background: #eef2f7; color: #333; padding: 1px 9px;
                border-radius: 10px; font-size: 12px; font-weight: 700; }
  .panel p { margin: 0 0 10px; color: #666; font-size: 12.5px; }
  ul { list-style: none; padding: 0; margin: 0; max-height: 460px;
       overflow-y: auto; border-top: 1px solid #eee; }
  li.prod { padding: 7px 8px; border-top: 1px solid #f0f0f0; cursor: pointer; }
  li.prod:hover { background: #f7fafc; }
  li.prod.mal { background: #ffe1e1; }
  li.prod.mal .txt { text-decoration: line-through; color: #a00; }
  .cab { display: flex; align-items: flex-start; gap: 10px; }
  .nom { flex: 1; padding: 3px 7px; border-radius: 4px; user-select: all; }
  .nom:hover { background: #fff3cd; }
  .txt { font-weight: 600; }
  .mark { flex: 0 0 auto; width: 28px; height: 28px; border-radius: 6px;
          border: 1px solid #ccc; background: #fff; color: #a00; cursor: pointer;
          font-size: 15px; font-weight: 700; }
  .mark:hover { background: #ffe1e1; border-color: #e33; }
  li.prod.mal .mark { background: #e33; color: #fff; border-color: #b00; }
  .meta { font-size: 12px; color: #666; margin-top: 2px; padding-left: 7px;
          display: flex; gap: 14px; flex-wrap: wrap; align-items: center; }
  .ean { font-family: ui-monospace, Consolas, monospace; }
  .precio { font-weight: 700; color: #0a7d32; }
  .dto { background: #0a7d32; color: #fff; padding: 1px 6px; border-radius: 3px;
         font-weight: 700; }
  .tag { padding: 1px 7px; border-radius: 3px; font-weight: 700; font-size: 11px; }
  .t-si { background: #dcfce7; color: #166534; }
  .t-no { background: #fee2e2; color: #991b1b; }
  .lnk { color: #06c; text-decoration: none; }
  .lnk:hover { text-decoration: underline; }
  .abajo { position: fixed; left: 0; right: 0; bottom: 0; background: #fff;
           border-top: 1px solid #ddd; padding: 11px 26px; display: flex;
           gap: 14px; align-items: center;
           box-shadow: 0 -2px 8px rgba(0,0,0,.08); }
  .reporte { font: inherit; padding: 9px 18px; border: none; border-radius: 6px;
             background: #0a7d32; color: #fff; font-weight: 700; cursor: pointer; }
  .limpiar { font: inherit; padding: 9px 14px; border: 1px solid #bbb;
             background: #fff; border-radius: 6px; cursor: pointer; color: #555; }
  .res { color: #666; }
  .vacio { color: #999; font-style: italic; padding: 8px; }
"""


def fila(s):
    nombre = html.escape(s.get("name") or "(sin nombre)")
    ean = html.escape(str(s.get("ean") or ""))
    link = s.get("link")
    precio = pesos(s.get("price"))
    dto = s.get("discount")
    api = s.get("api")
    car = s.get("carrito")
    ficha = s.get("ficha")

    def tag(valor, si="SÍ", no="NO"):
        if valor is None:
            return '<span class="tag t-no">?</span>'
        return (f'<span class="tag t-{"si" if valor else "no"}">'
                f'{si if valor else no}</span>')

    enlace = (f'<a class="lnk" href="{html.escape(link)}" target="_blank" '
              f'rel="noopener">abrir ficha</a>' if link
              else '<span class="lnk">sin link</span>')
    ficha_txt = ""
    if ficha is not None:
        ficha_txt = (f'<span>ficha visible: {tag(ficha)}</span>')
    return f"""<li class="prod" data-ean="{ean}">
      <div class="cab">
        <span class="nom"><span class="txt">{nombre}</span></span>
        <button class="mark" title="Marcar: este producto SÍ se puede comprar (falso negativo)">✗</button>
      </div>
      <div class="meta">
        <span class="ean">{ean}</span>
        <span class="precio">{precio}</span>
        {f'<span class="dto">{html.escape(dto)}</span>' if dto else ''}
        <span>API: {tag(api)}</span>
        <span>carrito: {tag(car, str(car) if car else "NO", "NO")}</span>
        {ficha_txt}
        {enlace}
      </div>
    </li>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(ESCRITORIO / NOMBRE))
    ap.add_argument("--por-grupo", type=int, default=40)
    ap.add_argument("--abrir", action="store_true")
    a = ap.parse_args()

    senales = cargar_senales()
    fuente = "señales medidas (150_tres_senales.py)"
    if not senales:
        senales = desde_base()
        fuente = "base de datos (no hay señales guardadas)"

    # agrupar: solo los grupos que hay que revisar a mano. `los_dos_si` es el
    # caso normal (todo bien) y no va en esta pagina.
    grupos = {k: [] for k in GRUPOS}
    for s in senales:
        g = clasificar(s)
        if g in grupos:
            grupos[g].append(s)

    rnd = random.Random(2026)
    html_grupos = []
    for clave, (titulo, explicacion, color) in GRUPOS.items():
        lista = grupos[clave]
        if not lista:
            continue
        rnd.shuffle(lista)
        muestra = lista[:a.por_grupo]
        filas = "\n".join(fila(s) for s in muestra)
        html_grupos.append(f"""
    <div class="panel" data-grupo="{clave}">
      <h3 style="border-left:5px solid {color}; padding-left:10px">
        {html.escape(titulo)}
        <span class="por">{len(lista)} en total</span>
      </h3>
      <p>{html.escape(explicacion)}</p>
      <ul>{"".join(x for x in [filas] if x.strip()) if filas else '<li class="vacio">nada</li>'}</ul>
    </div>""")

    hoy = datetime.now().strftime("%d/%m/%Y %H:%M")
    total = sum(len(v) for v in grupos.values())

    doc = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>Productos inválidos — MarketMax</title>
<style>{CSS}</style></head>
<body>
  <h1>Productos inválidos — MarketMax</h1>
  <div class="sub">
    Generado el <b>{hoy}</b> · {total} productos sospechosos · fuente: {html.escape(fuente)}<br>
    <b>Qué hacer:</b> abrí la ficha de cada producto. Si <b>se puede comprar</b>,
    apretá <b>✗</b>: significa que lo estamos escondiendo sin motivo
    (un falso negativo). Al final, <b>Generar reporte</b> descarga los marcados
    para corregirlos.
  </div>
  {"".join(html_grupos) if html_grupos else '<div class="panel"><p>No hay productos sospechosos.</p></div>'}
  <div class="abajo">
    <button class="reporte" onclick="reporte()">⬇ Generar reporte .txt</button>
    <button class="limpiar" onclick="limpiar()">Limpiar marcas</button>
    <span class="res" id="res"></span>
  </div>
<script>
function actualizar() {{
  const n = document.querySelectorAll('li.prod.mal').length;
  document.getElementById('res').textContent =
    n ? `${{n}} producto(s) marcados como comprables` : 'Ninguno marcado todavía';
}}
for (const li of document.querySelectorAll('li.prod')) {{
  const b = li.querySelector('.mark');
  if (b) b.onclick = e => {{ e.stopPropagation(); li.classList.toggle('mal'); actualizar(); }};
  const nom = li.querySelector('.nom');
  if (nom) nom.onclick = () => {{
    const r = document.createRange(); r.selectNodeContents(nom);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  }};
}}
function limpiar() {{
  if (!confirm('¿Borrar todas las marcas?')) return;
  for (const li of document.querySelectorAll('li.prod.mal')) li.classList.remove('mal');
  actualizar();
}}
function reporte() {{
  const L = ['REPORTE DE PRODUCTOS INVALIDOS — MarketMax',
             'Generado: ' + new Date().toLocaleString('es-AR'), ''];
  let n = 0;
  for (const p of document.querySelectorAll('.panel')) {{
    const mal = [...p.querySelectorAll('li.prod.mal')];
    if (!mal.length) continue;
    L.push('='.repeat(64));
    L.push(p.querySelector('h3').textContent.trim());
    L.push('='.repeat(64));
    for (const li of mal) {{
      n++;
      const ean = li.querySelector('.ean').textContent.trim();
      const nom = li.querySelector('.txt').textContent.trim();
      const pr = li.querySelector('.precio').textContent.trim();
      const a = li.querySelector('.lnk');
      L.push('  [CANDIDATO] ' + nom);
      L.push('              EAN:    ' + ean);
      L.push('              precio: ' + pr);
      L.push('              link:   ' + (a && a.href ? a.href : '(sin link)'));
    }}
    L.push('');
  }}
  L.push('='.repeat(64));
  L.push('TOTAL: ' + n + ' productos que se pueden comprar y estamos escondiendo');
  const blob = new Blob([L.join('\\n')], {{type: 'text/plain;charset=utf-8'}});
  const el = document.createElement('a');
  el.href = URL.createObjectURL(blob);
  el.download = 'reporte_invalidos_' + {2026} + '.txt';
  el.click();
  setTimeout(() => URL.revokeObjectURL(el.href), 4000);
}}
actualizar();
</script>
</body></html>"""

    salida = Path(a.salida)
    salida.write_text(doc, encoding="utf-8")
    print(f"[OK] {salida}")
    for clave, lista in grupos.items():
        if lista:
            print(f"     {clave:<22} {len(lista):>6}")
    if a.abrir:
        import os
        os.startfile(str(salida))  # noqa: S606


if __name__ == "__main__":
    main()
