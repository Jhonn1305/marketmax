"""generar_muestras.py — muestra de productos para revisar a mano.

Escribe en el Escritorio un HTML que se abre en el navegador. Por cada
supermercado muestra 10 productos al azar TOMADOS DE PRODUCTOS CON STOCK Y
PRECIO (un agotado no se puede comprobar y solo hace ruido).

Que se puede hacer en el archivo:
  - Cargar otra tanda de 10 del mismo super (boton "Otra tanda" de cada bloque).
  - Marcar un producto como INCORRECTO (boton ✗) o dejarlo bien (✓).
  - Al final, "Generar reporte" descarga un .txt con todos los marcados
    incorrectos y los correctos, para pasarlo al que programa.

Uso:
    python generar_muestras.py                     # muestra del dia
    python generar_muestras.py --semilla=7         # otra muestra
    python generar_muestras.py --por-super=15      # 15 en vez de 10
    python generar_muestras.py --abrir             # y la abre al terminar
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
ESCRITORIO = Path(r"D:\Escritorio")
NOMBRE_ARCHIVO = "Revisar productos MarketMax.html"


def pesos(v):
    return "-" if v is None else "$" + f"{v:,.0f}".replace(",", ".")


def leer(con, sid):
    """Todos los productos revisables de un super (con stock y precio)."""
    return con.execute("""
        SELECT p.ean, p.name, p.brand, sp.price, sp.discount, sp.link
        FROM products p
        JOIN store_prices sp ON sp.ean = p.ean
        WHERE sp.store_id = ?
          AND sp.available = 1
          AND sp.price IS NOT NULL
          AND p.quarantine = 0
          AND p.name IS NOT NULL
          AND length(trim(p.name)) > 3
    """, (sid,)).fetchall()


def fila_html(r, super_nombre):
    ean, nom, marca, precio, dto, link = r
    enlace = (f'<a class="lnk" href="{html.escape(link)}" target="_blank" '
              f'rel="noopener">abrir en {html.escape(super_nombre)}</a>'
              if link else '<span class="sinl">sin link</span>')
    return f"""<li class="prod">
      <div class="cab">
        <span class="nom" title="Clic para seleccionar y copiar"><span class="txt">{html.escape(nom or '')}</span></span>
        <button class="mark" title="Marcar como INCORRECTO">✗</button>
      </div>
      <div class="meta">
        <span class="ean">{html.escape(ean or '')}</span>
        <span class="precio">{pesos(precio)}</span>
        {f'<span class="dto">{html.escape(dto)}</span>' if dto else ''}
        {enlace}
      </div>
    </li>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(ESCRITORIO / NOMBRE_ARCHIVO))
    ap.add_argument("--semilla", type=int, default=None,
                    help="misma semilla = misma muestra; sin esto usa la fecha")
    ap.add_argument("--por-super", type=int, default=10)
    ap.add_argument("--abrir", action="store_true")
    a = ap.parse_args()

    semilla = a.semilla if a.semilla is not None else int(datetime.now().strftime("%Y%m%d"))
    rnd = random.Random(semilla)

    con = sqlite3.connect(DB)
    supers = con.execute(
        "SELECT id, nombre, color FROM stores WHERE activo = 1 ORDER BY orden"
    ).fetchall()

    # Todos los productos van EMBEBIDOS en el archivo: asi el boton "Otra tanda"
    # funciona sin servidor ni conexion, y no hay que regenerar el archivo.
    datos = {}
    for sid, nombre, color in supers:
        filas = leer(con, sid)
        rnd.shuffle(filas)
        datos[sid] = {
            "nombre": nombre,
            "color": color,
            "items": [{"ean": e, "name": n, "price": p, "dto": d, "link": l}
                      for e, n, _m, p, d, l in filas],
        }
    con.close()

    hoy = datetime.now().strftime("%d/%m/%Y %H:%M")
    bloques = []
    for sid, d in datos.items():
        visibles = d["items"][:a.por_super]
        lis = "\n".join(
            fila_html((i["ean"], i["name"], None, i["price"], i["dto"], i["link"]), d["nombre"])
            for i in visibles)
        bloques.append(f"""
    <section data-sid="{html.escape(sid)}">
      <h2 style="border-left:6px solid {html.escape(d['color'])}">
        {html.escape(d['nombre'])}
        <small class="cuenta">0 marcados</small>
        <button class="otra" data-sid="{html.escape(sid)}">↻ Otra tanda de {a.por_super}</button>
      </h2>
      <ul class="lista">{lis}</ul>
      <div class="vacio" hidden>no quedan más productos con stock en este súper</div>
    </section>""")

    doc = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>Revisar productos — MarketMax</title>
<style>
  body {{ font: 14px system-ui, "Segoe UI", sans-serif; margin: 0; padding: 22px 26px 90px;
         background: #f4f5f7; color: #1b1b1b; }}
  h1 {{ font-size: 20px; margin: 0 0 4px; }}
  .sub {{ color: #666; margin-bottom: 16px; font-size: 13px; line-height: 1.5; }}
  .sub b {{ color: #111; }}
  section {{ background: #fff; border-radius: 8px; padding: 12px 16px 4px;
             margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.12); }}
  h2 {{ font-size: 15px; margin: 0 0 6px; padding-left: 10px; display: flex;
        align-items: center; gap: 12px; }}
  h2 small {{ color: #888; font-weight: normal; font-size: 12px; }}
  h2 .otra {{ margin-left: auto; font: inherit; font-size: 12px; padding: 5px 12px;
              border: 1px solid #06c; background: #fff; color: #06c; border-radius: 6px;
              cursor: pointer; font-weight: 600; }}
  h2 .otra:hover {{ background: #06c; color: #fff; }}
  ul {{ list-style: none; padding: 0; margin: 0; }}
  li.prod {{ padding: 7px 8px; border-top: 1px solid #eee; border-radius: 5px; }}
  li.prod:first-child {{ border-top: none; }}
  li.prod.mal {{ background: #ffe1e1; }}
  li.prod.mal .txt {{ text-decoration: line-through; color: #a00; }}
  .cab {{ display: flex; align-items: flex-start; gap: 10px; }}
  .nom {{ cursor: pointer; padding: 3px 7px; border-radius: 4px; user-select: all; flex: 1; }}
  .nom:hover {{ background: #fff3cd; }}
  .txt {{ font-weight: 600; }}
  .mark {{ flex: 0 0 auto; width: 28px; height: 28px; border-radius: 6px;
           border: 1px solid #ccc; background: #fff; color: #a00; cursor: pointer;
           font-size: 15px; font-weight: 700; line-height: 1; }}
  .mark:hover {{ background: #ffe1e1; border-color: #e33; }}
  li.prod.mal .mark {{ background: #e33; color: #fff; border-color: #b00; }}
  .meta {{ font-size: 12px; color: #666; margin-top: 2px; padding-left: 7px;
           display: flex; gap: 14px; flex-wrap: wrap; align-items: center; }}
  .ean {{ font-family: ui-monospace, Consolas, monospace; }}
  .precio {{ font-weight: 700; color: #0a7d32; }}
  .dto {{ background: #0a7d32; color: #fff; padding: 1px 6px; border-radius: 3px;
          font-weight: 700; }}
  .lnk {{ color: #06c; text-decoration: none; }}
  .lnk:hover {{ text-decoration: underline; }}
  .sinl {{ color: #c0392b; }}
  .vacio {{ color: #999; font-style: italic; padding: 8px; }}
  .barra {{ position: sticky; top: 0; background: #fff; padding: 10px 14px;
            border-radius: 8px; margin-bottom: 14px; box-shadow: 0 1px 4px rgba(0,0,0,.15);
            display: flex; gap: 12px; align-items: center; flex-wrap: wrap; z-index: 5; }}
  .barra input {{ font: inherit; padding: 7px 10px; border: 2px solid #06c; border-radius: 6px;
                  min-width: 340px; }}
  .barra button {{ font: inherit; padding: 7px 14px; border: none; border-radius: 6px;
                   background: #06c; color: #fff; cursor: pointer; font-weight: 600; }}
  .prog {{ font-weight: 700; }}
  .abajo {{ position: fixed; left: 0; right: 0; bottom: 0; background: #fff;
            border-top: 1px solid #ddd; padding: 11px 26px; display: flex;
            gap: 14px; align-items: center; box-shadow: 0 -2px 8px rgba(0,0,0,.08); }}
  .abajo .res {{ color: #666; }}
  .reporte {{ font: inherit; padding: 9px 18px; border: none; border-radius: 6px;
              background: #0a7d32; color: #fff; font-weight: 700; cursor: pointer; }}
  .reporte:hover {{ background: #086427; }}
  .limpiar {{ font: inherit; padding: 9px 14px; border: 1px solid #bbb; background: #fff;
              border-radius: 6px; cursor: pointer; color: #555; }}
</style></head>
<body>
  <h1>Revisar productos — MarketMax</h1>
  <div class="sub">
    Muestra del <b>{hoy}</b> (semilla <b>{semilla}</b>). Solo productos que el súper
    <b>tiene con stock y precio</b>.<br>
    <b>Cómo revisar:</b> clic en el nombre → queda seleccionado → Ctrl+C → pegalo en el
    buscador de MarketMax. Si aparece <b>ese</b> producto con <b>ese</b> nombre, está bien.
    Si no aparece, está mal: apretá <b>✗</b> para marcarlo.<br>
    El botón <b>↻ Otra tanda</b> de cada súper carga 10 nuevos al azar de ese súper.
  </div>

  <div class="barra">
    <input id="q" placeholder="Pegá acá el nombre y Enter para buscar en MarketMax" autofocus>
    <button onclick="buscar(true)">Buscar</button>
    <span class="prog" id="prog"></span>
  </div>

  {"".join(bloques)}

  <div class="abajo">
    <button class="reporte" onclick="reporte()">⬇ Generar reporte .txt</button>
    <button class="limpiar" onclick="limpiar()">Limpiar marcas</button>
    <span class="res" id="res"></span>
  </div>

<script>
const DATOS = {json.dumps(datos, ensure_ascii=False)};
const POR_SUPER = {a.por_super};
// Cuantos se mostraron de cada super (para pedir la tanda siguiente desde ahi)
const usados = {{}};
for (const sid in DATOS) usados[sid] = Math.min(POR_SUPER, DATOS[sid].items.length);

function pesos(v) {{
  if (v === null || v === undefined) return '-';
  return '$' + Math.round(v).toLocaleString('es-AR');
}}

function buscar(abrir) {{
  const t = document.getElementById('q').value.trim();
  if (!t) return;
  const url = 'http://localhost:3000/?q=' + encodeURIComponent(t);
  if (abrir) window.open(url, 'mm'); else return url;
}}

function pintarLista(sid) {{
  const sec = document.querySelector(`section[data-sid="${{sid}}"]`);
  const ul = sec.querySelector('.lista');
  const desde = Math.min(POR_SUPER, DATOS[sid].items.length) * (sec.dataset.tanda || 0);
  const tanda = DATOS[sid].items.slice(desde, desde + POR_SUPER);
  if (!tanda.length) {{
    sec.querySelector('.vacio').hidden = false;
    ul.innerHTML = '';
    return;
  }}
  sec.querySelector('.vacio').hidden = true;
  ul.innerHTML = tanda.map(it => `
    <li class="prod">
      <div class="cab">
        <span class="nom"><span class="txt">${{esc(it.name || '')}}</span></span>
        <button class="mark" title="Marcar como INCORRECTO">✗</button>
      </div>
      <div class="meta">
        <span class="ean">${{esc(it.ean || '')}}</span>
        <span class="precio">${{pesos(it.price)}}</span>
        ${{it.dto ? `<span class="dto">${{esc(it.dto)}}</span>` : ''}}
        ${{it.link ? `<a class="lnk" href="${{esc(it.link)}}" target="_blank" rel="noopener">abrir en ${{esc(DATOS[sid].nombre)}}</a>` : '<span class="sinl">sin link</span>'}}
      </div>
    </li>`).join('');
  enganchar(sec);
  actualizar();
}}

function esc(s) {{
  return String(s).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
}}

function enganchar(scope) {{
  for (const el of scope.querySelectorAll('.nom')) {{
    el.onclick = () => {{
      const r = document.createRange();
      r.selectNodeContents(el);
      const s = getSelection(); s.removeAllRanges(); s.addRange(r);
      document.getElementById('q').value = el.querySelector('.txt').textContent.trim();
    }};
    el.ondblclick = () => buscar(true);
  }}
  for (const b of scope.querySelectorAll('.mark')) {{
    b.onclick = () => {{
      b.closest('li.prod').classList.toggle('mal');
      actualizar();
    }};
  }}
}}

// Boton "Otra tanda" de cada super
for (const b of document.querySelectorAll('.otra')) {{
  b.onclick = () => {{
    const sid = b.dataset.sid;
    const sec = document.querySelector(`section[data-sid="${{sid}}"]`);
    sec.dataset.tanda = String(Number(sec.dataset.tanda || 0) + 1);
    pintarLista(sid);
  }};
}}

function actualizar() {{
  let ok = 0, mal = 0;
  for (const sec of document.querySelectorAll('section')) {{
    const n = sec.querySelectorAll('li.prod.mal').length;
    const t = sec.querySelectorAll('li.prod').length;
    sec.querySelector('.cuenta').textContent = n ? `${{n}} mal de ${{t}}` : `${{t}} en pantalla`;
    mal += n;
    ok += t - n;
  }}
  document.getElementById('prog').textContent = `${{ok}} bien · ${{mal}} mal`;
  document.getElementById('res').textContent =
    mal ? `${{mal}} producto(s) marcados como incorrectos` : 'Todavía no marcaste ninguno';
}}

function limpiar() {{
  if (!confirm('¿Borrar todas las marcas?')) return;
  for (const li of document.querySelectorAll('li.prod.mal')) li.classList.remove('mal');
  actualizar();
}}

function reporte() {{
  const L = [];
  const ahora = new Date().toLocaleString('es-AR');
  L.push('REPORTE DE REVISION — MarketMax');
  L.push('Generado: ' + ahora);
  L.push('Semilla de la muestra: {semilla}');
  L.push('');
  let totalMal = 0, totalBien = 0;
  for (const sec of document.querySelectorAll('section')) {{
    const sid = sec.dataset.sid;
    const nombre = DATOS[sid].nombre;
    const items = [...sec.querySelectorAll('li.prod')];
    if (!items.length) continue;
    const mal = items.filter(li => li.classList.contains('mal'));
    const bien = items.filter(li => !li.classList.contains('mal'));
    totalMal += mal.length; totalBien += bien.length;
    L.push('='.repeat(64));
    L.push(nombre.toUpperCase() + '  —  ' + mal.length + ' mal de ' + items.length);
    L.push('='.repeat(64));
    if (!mal.length) L.push('  (ninguno marcado como incorrecto)');
    for (const li of mal) {{
      const n = li.querySelector('.txt').textContent.trim();
      const ean = li.querySelector('.ean').textContent.trim();
      const pr = li.querySelector('.precio').textContent.trim();
      const dto = li.querySelector('.dto');
      const link = li.querySelector('.lnk');
      L.push('  [MAL] ' + n);
      L.push('        EAN:    ' + ean);
      L.push('        precio: ' + pr + (dto ? '  (' + dto.textContent.trim() + ')' : ''));
      if (link) L.push('        link:   ' + link.href);
    }}
    L.push('');
    L.push('  --- los que estaban BIEN (' + bien.length + ') ---');
    for (const li of bien) {{
      const n = li.querySelector('.txt').textContent.trim();
      L.push('  [ok]  ' + n);
    }}
    L.push('');
  }}
  L.push('='.repeat(64));
  L.push('RESUMEN: ' + totalBien + ' bien, ' + totalMal + ' mal');
  if (totalMal === 0) L.push('No se marcó ningún producto como incorrecto.');

  const txt = L.join('\\n');
  const blob = new Blob([txt], {{type: 'text/plain;charset=utf-8'}});
  const a = document.createElement('a');
  const f = 'reporte_revision_' + {semilla} + '.txt';
  a.href = URL.createObjectURL(blob);
  a.download = f;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}}

// arranque
for (const sid in DATOS) pintarLista(sid);
</script>
</body></html>"""

    salida = Path(a.salida)
    salida.write_text(doc, encoding="utf-8")
    print(f"[OK] {salida}")
    for sid, d in datos.items():
        print(f"     {d['nombre']:<12} {len(d['items'])} productos revisables")
    if a.abrir:
        import os
        os.startfile(str(salida))  # noqa: S606


if __name__ == "__main__":
    main()
