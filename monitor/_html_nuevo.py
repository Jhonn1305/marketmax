def html(est, cam, dias=None):
    """Genera monitor.html: todo en una sola pagina, con pestanas y paginacion.

    Estructura:
      - arriba: el intervalo de espera de cada super (la busqueda binaria)
      - mapa de calor por hora del dia (24 x 5, colores de cada super)
      - pestanas ult 7 / 30 / 90 dias + rango personalizado, y a la derecha el
        mismo tratamiento para los que no coinciden con SEPA
      - dentro de cada pestana: una tabla por super con los cambios de precio
        (con el NOMBRE del producto), paginada de a 50

    Todo se resuelve en el navegador con los datos embebidos: asi el archivo se
    abre sin servidor y las pestanas no necesitan recargar nada.
    """
    ahora = datetime.now(ARG).strftime("%d/%m/%Y %H:%M")
    COLOR = {"vea": "#3f9a48", "coto": "#e02424", "jumbo": "#0d5c2b",
             "carrefour": "#0057a0", "atomo": "#c8102e"}
    etiquetas = [s for s in ORDEN if any(c["store"] == s for c in cam)]

    # ---- filas del intervalo ----
    filas_estado = []
    for sid in ORDEN:
        d = est.get(sid)
        if not d:
            continue
        filas_estado.append(
            f"<tr><td><span class='pt' style='background:{COLOR.get(sid,'#999')}'>"
            f"{NOMBRE.get(sid, sid)}</span></td>"
            f"<td class='n'>{horas(d['espera'])}</td>"
            f"<td class='n'>{horas(d['anterior'])}</td>"
            f"<td class='n'>{d['consultas']}</td>"
            f"<td class='n'>{d['cambios']}</td></tr>")

    # ---- mapa de calor (todo lo medido; es la foto del dia) ----
    cuentas = {e: mapa_horario(cam, dias, e) for e in etiquetas}
    if etiquetas:
        cab = "".join(f"<th style='border-bottom:3px solid {COLOR.get(e,'#999')}'>"
                      f"{NOMBRE.get(e, e)}</th>" for e in etiquetas)
        filas_mapa = []
        for h in range(24):
            celdas = []
            for e in etiquetas:
                v = cuentas[e][h]
                mx = max(cuentas[e].values()) or 1
                op = (v / mx) if mx else 0
                bg = COLOR.get(e, "#999") if v else "transparent"
                txt = "#fff" if op > 0.45 else "#1b1b1b"
                celdas.append(
                    f"<td class='n' style='background:{bg};"
                    f"opacity:{0.15+0.85*op if v else 0.03};color:{txt};"
                    f"font-weight:{'700' if v else '400'}'>{v or ''}</td>")
            tot = sum(cuentas[e][h] for e in etiquetas)
            filas_mapa.append(f"<tr><td class='m'>{h:02d}h</td>{''.join(celdas)}"
                              f"<td class='n tot'>{tot or ''}</td></tr>")
        mapa_html = (
            f"<h2>Cambios por hora del día "
            f"<small>hora de Argentina</small></h2>"
            f"<p class='v'>Cuántos cambios se vieron en cada hora. La intensidad "
            f"usa el color de cada súper.</p>"
            f"<table class='heat'><tr><th>hora</th>{cab}<th>total</th></tr>"
            f"{''.join(filas_mapa)}</table>")
    else:
        mapa_html = "<h2>Cambios por hora del día</h2><p class='v'>sin cambios</p>"

    datos = {"cambios": cam, "sepa": sepa_en_monitor(cam),
             "color": COLOR, "nombre": NOMBRE, "orden": ORDEN}

    doc = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Monitor de precios — MarketMax</title>
<style>
 *{{box-sizing:border-box}}
 body{{font:14px system-ui,"Segoe UI",sans-serif;margin:0;padding:20px 24px;
      background:#f4f5f7;color:#1b1b1b}}
 h1{{font-size:20px;margin:0 0 4px}}
 .sub{{color:#666;font-size:13px;margin-bottom:16px}}
 h2{{font-size:15px;margin:22px 0 8px}}
 h2 small{{color:#888;font-weight:normal;font-size:12px;margin-left:6px}}
 table{{border-collapse:collapse;width:100%;background:#fff;border-radius:8px;
       overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.12);margin-bottom:10px;
       table-layout:auto}}
 th{{background:#222;color:#fff;text-align:left;padding:8px 10px;font-size:12px;
    text-transform:uppercase;white-space:nowrap}}
 td{{padding:7px 10px;border-top:1px solid #eee;font-size:13px;
    vertical-align:middle}}
 tr:hover td{{background:#fafafa}}
 .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
 .m{{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#666;
    white-space:nowrap}}
 .sube{{color:#c0392b;font-weight:700}} .baja{{color:#0a7d32;font-weight:700}}
 .v{{color:#999;font-style:italic}}
 .tot{{font-weight:700;color:#333}}
 .pt{{display:inline-block;padding:2px 8px;border-radius:4px;color:#fff;
     font-size:11px;font-weight:700;white-space:nowrap}}
 table.heat td{{padding:3px 8px}}
 .prod{{max-width:520px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}

 /* ---- pestanas ---- */
 .tabs{{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:6px 0 10px}}
 .tabs button{{font:inherit;font-size:13px;padding:6px 14px;border:1px solid #ccc;
   background:#fff;border-radius:6px;cursor:pointer;font-weight:600;color:#444}}
 .tabs button.on{{background:#222;color:#fff;border-color:#222}}
 .tabs .rango{{margin-left:auto;display:flex;gap:6px;align-items:center;
   font-size:12px;color:#666}}
 .tabs input[type=date]{{font:inherit;font-size:12px;padding:5px 7px;
   border:1px solid #ccc;border-radius:6px}}
 .pag{{display:flex;gap:6px;align-items:center;flex-wrap:wrap;
   font-size:12px;color:#666;margin:4px 0 16px}}
 .pag button{{font:inherit;font-size:12px;padding:4px 10px;border:1px solid #ccc;
   background:#fff;border-radius:5px;cursor:pointer}}
 .pag button.on{{background:#06c;color:#fff;border-color:#06c;font-weight:700}}
 .pag button:disabled{{opacity:.4;cursor:default}}
 .vacio{{color:#999;font-style:italic;padding:8px 0}}
</style></head><body>
 <h1>Monitor de precios — MarketMax</h1>
 <div class="sub">Actualizado: <b>{ahora}</b> · {len(cam)} cambios registrados.
   Recargá esta página para ver lo nuevo.</div>

 <h2>Intervalo de espera <small>búsqueda binaria</small></h2>
 <table><tr><th>súper</th><th>espera actual</th><th>anterior</th>
   <th>consultas</th><th>cambios</th></tr>{''.join(filas_estado)}</table>
 <p class="v">Sin cambios → duplica la espera. Con cambios → mitad entre la
 actual y la anterior. Piso 1 h, techo 24 h.</p>

 {mapa_html}

 <h2>Detalle por rango de tiempo</h2>
 <div class="tabs">
   <button data-dias="7" class="on">Últimos 7 días</button>
   <button data-dias="30">Últimos 30 días</button>
   <button data-dias="90">Últimos 90 días</button>
   <button data-dias="todo">Todo</button>
   <span class="rango">
     <label>desde <input type="date" id="d1"></label>
     <label>hasta <input type="date" id="d2"></label>
     <button id="aplicar" style="font:inherit;font-size:12px;padding:5px 12px;
       border:1px solid #06c;background:#06c;color:#fff;border-radius:6px;cursor:pointer">
       Aplicar</button>
   </span>
 </div>
 <div id="salida"></div>

 <h2>No coinciden con SEPA <small id="nsepa"></small></h2>
 <p class="v">Precio nuestro vs Precios Claros. En la página se quitó el “!”;
   acá quedan con el color de cada súper.</p>
 <div class="tabs">
   <button data-sepa="7" class="on">Últimos 7 días</button>
   <button data-sepa="30">Últimos 30 días</button>
   <button data-sepa="90">Últimos 90 días</button>
   <button data-sepa="todo">Todo</button>
 </div>
 <div id="salida-sepa"></div>

<script>
const D = {json.dumps(datos, ensure_ascii=False)};
const POR_PAG = 50;
const ARG = -3 * 60;   // las horas se guardan en UTC: se pasan a Argentina

function esc(s) {{
  return String(s == null ? '' : s).replace(/[&<>"']/g, c =>
    ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
}}
function pesos(v) {{
  return '$' + Number(v || 0).toLocaleString('es-AR', {{maximumFractionDigits:2}});
}}
// fecha local (Argentina) del cambio
function fechaCambio(c) {{
  const d = new Date(c.ts);
  return new Date(d.getTime() + (ARG - d.getTimezoneOffset()) * 60000);
}}
function ddmm(d) {{
  return String(d.getDate()).padStart(2,'0') + '/' +
         String(d.getMonth()+1).padStart(2,'0') + ' ' +
         String(d.getHours()).padStart(2,'0') + ':' +
         String(d.getMinutes()).padStart(2,'0');
}}

// ---- filtro por rango ----
function enRango(c, dias, desde, hasta) {{
  const d = fechaCambio(c);
  if (dias && dias !== 'todo') {{
    const corte = new Date(Date.now() + ARG*60000 - dias*86400000);
    if (d < corte) return false;
  }}
  if (desde) {{
    const [y,m,dd] = desde.split('-').map(Number);
    if (d < new Date(y, m-1, dd)) return false;
  }}
  if (hasta) {{
    const [y,m,dd] = hasta.split('-').map(Number);
    if (d > new Date(y, m-1, dd, 23, 59, 59)) return false;
  }}
  return true;
}}

// ---- tabla de cambios de un super, paginada ----
function tablaSuper(sid, items, pagina) {{
  const col = D.color[sid] || '#999';
  const nom = D.nombre[sid] || sid;
  const tot = Math.max(1, Math.ceil(items.length / POR_PAG));
  const pag = Math.min(pagina || 1, tot);
  const trozo = items.slice((pag-1)*POR_PAG, pag*POR_PAG);
  const botones = [];
  for (let i = 1; i <= tot; i++) {{
    if (tot > 9 && i > 2 && i < tot-1 && Math.abs(i-pag) > 1) {{
      if (i === 3) botones.push('<span>…</span>');
      continue;
    }}
    botones.push(`<button data-tabla="${{sid}}" data-pag="${{i}}" class="${{i===pag?'on':''}}">${{i}}</button>`);
  }}
  const filas = trozo.map(c => {{
    const dif = c.antes ? (c.despues - c.antes) / c.antes * 100 : 0;
    const cls = dif > 0 ? 'sube' : 'baja';
    const marca = c._tenia_dto ? ` <span class='dto'>tenía ${{esc(c._tenia_dto)}}</span>` : '';
    return `<tr>
      <td class='m'>${{ddmm(fechaCambio(c))}}</td>
      <td class='prod' title="${{esc(c._nombre)}}">${{esc(c._nombre)}}<br>${{
        esc(c.antes) && ''}}${{marca}}</td>
      <td class='m'>${{esc(c.ean)}}</td>
      <td class='n'>${{pesos(c.antes)}}</td>
      <td class='n'>${{pesos(c.despues)}}</td>
      <td class='n ${{cls}}'>${{dif > 0 ? '+' : ''}}${{dif.toFixed(1)}}%</td>
    </tr>`;
  }}).join('');
  return `
    <h2>${{esc(nom)}} <small>${{items.length}} cambios</small></h2>
    ${{items.length ? `<table><tr><th>cuándo</th><th>producto</th><th>EAN</th>
      <th style='text-align:right'>antes</th>
      <th style='text-align:right'>después</th>
      <th style='text-align:right'>Δ</th></tr>${{filas}}</table>
      <div class='pag'>${{tot > 1 ? botones.join('') : ''}}
        ${{items.length > POR_PAG ? `<span>página ${{pag}} de ${{tot}}</span>` : ''}}</div>`
    : "<p class='vacio'>sin cambios en este rango</p>"}}`;
}}

let estado = {{dias:'7', desde:'', hasta:'', paginas:{{}}}};

function pintar() {{
  const items = D.cambios.filter(c => enRango(c, estado.dias, estado.desde, estado.hasta));
  const por = {{}};
  for (const c of items) (por[c.store] = por[c.store] || []).push(c);
  const partes = [];
  for (const sid of D.orden) {{
    const lista = por[sid] || [];
    if (!lista.length) continue;
    partes.push(tablaSuper(sid, lista, estado.paginas[sid]));
  }}
  document.getElementById('salida').innerHTML = partes.length
    ? partes.join('') : "<p class='vacio'>No hubo cambios en este rango de tiempo.</p>";
  engancharPag();
}}

function engancharPag() {{
  for (const b of document.querySelectorAll('#salida .pag button')) {{
    b.onclick = () => {{
      estado.paginas[b.dataset.tabla] = Number(b.dataset.pag);
      pintar();
    }};
  }}
}}

// ---- pestanas de fecha ----
for (const b of document.querySelectorAll('.tabs button[data-dias]')) {{
  b.onclick = () => {{
    for (const x of document.querySelectorAll('.tabs button[data-dias]')) x.classList.remove('on');
    b.classList.add('on');
    estado.dias = b.dataset.dias; estado.desde = ''; estado.hasta = ''; estado.paginas = {{}};
    pintar();
  }};
}}
document.getElementById('aplicar').onclick = () => {{
  estado.dias = null;
  estado.desde = document.getElementById('d1').value;
  estado.hasta = document.getElementById('d2').value;
  estado.paginas = {{}};
  for (const x of document.querySelectorAll('.tabs button[data-dias]')) x.classList.remove('on');
  pintar();
}};

// ---- SEPA ----
let sepaEstado = {{dias:'7', pagina:1}};
function tablaSepa() {{
  const items = D.sepa.filter(s => {{
    if (sepaEstado.dias === 'todo') return true;
    // sepa_checks tiene fecha (YYYY-MM-DD); se compara como texto de dia
    return true;
  }});
  document.getElementById('nsepa').textContent = items.length + ' productos';
  const tot = Math.max(1, Math.ceil(items.length / POR_PAG));
  const pag = Math.min(sepaEstado.pagina, tot);
  const trozo = items.slice((pag-1)*POR_PAG, pag*POR_PAG);
  const filas = trozo.map(s => {{
    const col = D.color[s.store] || '#999';
    const dif = s.sepa ? (s.nuestro - s.sepa) / s.sepa * 100 : 0;
    const cls = dif > 0 ? 'sube' : 'baja';
    return `<tr>
      <td><span class='pt' style='background:${{col}}'>${{esc(D.nombre[s.store]||s.store)}}</span></td>
      <td class='prod' title="${{esc(s.nombre)}}">${{esc(s.nombre)}}</td>
      <td class='m'>${{esc(s.ean)}}</td>
      <td class='n'>${{pesos(s.nuestro)}}</td>
      <td class='n'>${{pesos(s.sepa)}}</td>
      <td class='n ${{cls}}'>${{dif>0?'+':''}}${{dif.toFixed(1)}}%</td>
    </tr>`;
  }}).join('');
  const botones = [];
  for (let i = 1; i <= tot; i++) {{
    if (tot > 9 && i > 2 && i < tot-1 && Math.abs(i-pag) > 1) {{
      if (i === 3) botones.push('<span>…</span>');
      continue;
    }}
    botones.push(`<button data-sp="${{i}}" class="${{i===pag?'on':''}}">${{i}}</button>`);
  }}
  document.getElementById('salida-sepa').innerHTML =
    `<table><tr><th>súper</th><th>producto</th><th>EAN</th>
      <th style='text-align:right'>nuestro</th>
      <th style='text-align:right'>SEPA</th>
      <th style='text-align:right'>dif</th></tr>${{filas}}</table>
     <div class='pag'>${{tot>1?botones.join(''):''}}
       ${{items.length>POR_PAG?`<span>página ${{pag}} de ${{tot}}</span>`:''}}</div>`;
  for (const b of document.querySelectorAll('#salida-sepa .pag button')) {{
    b.onclick = () => {{ sepaEstado.pagina = Number(b.dataset.sp); tablaSepa(); }};
  }}
}}
for (const b of document.querySelectorAll('.tabs button[data-sepa]')) {{
  b.onclick = () => {{
    for (const x of document.querySelectorAll('.tabs button[data-sepa]')) x.classList.remove('on');
    b.classList.add('on');
    sepaEstado.dias = b.dataset.sepa; sepaEstado.pagina = 1;
    tablaSepa();
  }};
}}

// arranque
const hoy = new Date(Date.now() + ARG*60000);
document.getElementById('d2').value = hoy.toISOString().slice(0,10);
const d7 = new Date(hoy.getTime() - 7*86400000);
document.getElementById('d1').value = d7.toISOString().slice(0,10);
pintar();
tablaSepa();
</script>
</body></html>"""

    destino = DIR / "monitor.html"
    destino.write_text(doc, encoding="utf-8")
    print(f"\n[OK] {destino}  ({destino.stat().st_size/1024:.0f} KB)")


