"""ver.py — visor del monitor: resumen legible de lo medido hasta ahora.

Lee estado.json y cambios.jsonl y muestra:
  - el intervalo de espera actual de cada super (la busqueda binaria)
  - cuantos cambios hubo, a que hora y de cuanto fue cada uno
  - qué productos cambiaron mas de una vez en el mismo dia

Uso:
    python ver.py              # resumen
    python ver.py --cambios    # ademas, la lista de todos los cambios
    python ver.py --csv        # exporta cambios.csv para abrir en Excel
    python ver.py --html       # genera monitor.html para ver en el navegador
"""
import argparse
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Las horas se guardan en UTC. El usuario ve el MUNDO en hora de Argentina, asi
# que el mapa horario va en UTC-3: 21:13 UTC es 18:13 en Mendoza, y mostrar la
# hora UTC haria que el mapa apunte a la hora equivocada del dia.
ARG = timezone(timedelta(hours=-3))


def hora_arg(ts):
    return datetime.fromisoformat(ts).astimezone(ARG)

DIR = Path(__file__).resolve().parent
ESTADO = DIR / "estado.json"
CAMBIOS = DIR / "cambios.jsonl"
MADRE = DIR / "precios_base.json"
DB = Path(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

NOMBRE = {"vea": "VEA", "coto": "COTO", "jumbo": "Jumbo",
          "carrefour": "Carrefour", "atomo": "Átomo"}
ORDEN = ["vea", "coto", "jumbo", "carrefour", "atomo"]


def horas(s):
    if s is None:
        return "-"
    h = s / 3600
    return f"{h:.1f}h" if h < 24 else f"{h/24:.1f}d"


def cargar():
    est = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    cam = []
    if CAMBIOS.exists():
        for ln in open(CAMBIOS, encoding="utf-8"):
            try:
                cam.append(json.loads(ln))
            except ValueError:
                continue
    # El nombre del producto no esta en cambios.jsonl: se busca una vez en la
    # base y se pega en cada cambio. Sin esto las tablas son solo EANs.
    if cam and DB.exists():
        eans = {c["ean"] for c in cam}
        con = sqlite3.connect(DB)
        marcas = ",".join("?" * len(eans))
        nombres = {}
        for ean, nom, dto in con.execute(
                f"SELECT ean, name, NULL FROM products WHERE ean IN ({marcas})", list(eans)):
            nombres[ean] = nom
        con.close()
        for c in cam:
            c["_nombre"] = nombres.get(c["ean"]) or "(sin nombre)"
    return est, cam


def filtrar(cam, dias=None, desde=None, hasta=None):
    """Deja solo los cambios dentro del rango de fechas."""
    if not dias and not desde and not hasta:
        return cam
    corte = None
    if dias:
        corte = datetime.now(ARG) - timedelta(days=dias)
    out = []
    for c in cam:
        dt = hora_arg(c["ts"])
        if corte and dt < corte:
            continue
        if desde and dt.date() < desde:
            continue
        if hasta and dt.date() > hasta:
            continue
        out.append(c)
    return out


def mapa_horario(cam, dias=None, store=None):
    """Cuenta cuantos cambios hubo en cada hora del dia (0 a 23).

    Devuelve {hora: total}. `dias` limita a los ultimos N dias y `store` a un
    supermercado; sin argumentos cuenta todo lo que hay.
    """
    corte = None
    if dias:
        corte = datetime.now(ARG) - timedelta(days=dias)
    cuenta = {h: 0 for h in range(24)}
    for c in cam:
        if store and c["store"] != store:
            continue
        dt = hora_arg(c["ts"])
        if corte and dt < corte:
            continue
        cuenta[dt.hour] += 1
    return cuenta


def tabla(cuentas, etiquetas):
    """Arma la tabla hora x super, con el total por hora y por super.

    Devuelve las filas ya formateadas para imprimir en consola.
    """
    lineas = []
    cab = "  hora  " + "".join(f"{e:>11}" for e in etiquetas) + f"{'TOTAL':>8}"
    lineas.append(cab)
    lineas.append("  " + "-" * (len(cab) - 2))
    totales = [0] * len(etiquetas)
    for h in range(24):
        vals = [cuentas[e][h] for e in etiquetas]
        tot = sum(vals)
        for i, v in enumerate(vals):
            totales[i] += v
        # barra simple: hace visible de un vistazo donde se concentran
        barra = "#" * min(30, tot)
        lineas.append(f"  {h:>2}h   " + "".join(f"{v:>11}" for v in vals)
                      + f"{tot:>8}  {barra}")
    lineas.append("  " + "-" * (len(cab) - 2))
    lineas.append("  TOTAL " + "".join(f"{x:>11}" for x in totales)
                  + f"{sum(totales):>8}")
    return lineas


def sepa_en_monitor(cam):
    """Productos que no coinciden con SEPA, cruzados con los del monitor.

    Se leen de `sepa_checks` (estado 'difiere'). Se muestran en el monitor con
    la paleta de cada super, que es lo que se pidio: en la pagina se saco el
    "!" y esta es la vista donde quedan.
    """
    if not DB.exists():
        return []
    con = sqlite3.connect(DB)
    hay = con.execute("SELECT name FROM sqlite_master WHERE type=\'table\' "
                      "AND name=\'sepa_checks\'").fetchone()
    if not hay:
        con.close()
        return []
    filas = con.execute("""
        SELECT sc.ean, sc.store_id, sc.precio_sepa, sc.precio_nuestro,
               sc.sepa_desc, sc.racha, p.name, sc.fecha
        FROM sepa_checks sc LEFT JOIN products p ON p.ean = sc.ean
        WHERE sc.estado = 'difiere'
        ORDER BY abs(sc.precio_nuestro - sc.precio_sepa) DESC
    """).fetchall()
    con.close()
    # Se devuelve como dicts: en el HTML se busca con s.ean, s.nuestro, etc.
    return [{"ean": e, "store": sid, "sepa": ps, "nuestro": pn,
             "desc": d, "racha": r, "nombre": n or d or "(sin nombre)",
             "fecha": f}
            for e, sid, ps, pn, d, r, n, f in filas]


def resumen(est, cam):
    print("=" * 72)
    print(f"  MONITOR DE PRECIOS  —  {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    print("=" * 72)

    if MADRE.exists():
        m = json.loads(MADRE.read_text(encoding="utf-8"))
        print(f"\n  muestra: {len(m['base'].get('vea', {}))} productos por súper, "
              f"creada el {m.get('creado', '?')[:16].replace('T', ' ')}")

    print("\n  BÚSQUEDA BINARIA DEL INTERVALO")
    print(f"  {'súper':<12} {'espera':>8} {'anterior':>9} {'consultas':>10} {'cambios':>8}")
    print("  " + "-" * 52)
    for sid in ORDEN:
        d = est.get(sid)
        if not d:
            continue
        print(f"  {NOMBRE.get(sid, sid):<12} {horas(d['espera']):>8} "
              f"{horas(d['anterior']):>9} {d['consultas']:>10} {d['cambios']:>8}")

    if not cam:
        print("\n  Todavía no se registró ningún cambio.")
        return

    print(f"\n  CAMBIOS REGISTRADOS: {len(cam)}")
    por_super = defaultdict(list)
    for c in cam:
        por_super[c["store"]].append(c)

    # Muchos "cambios" son el FIN DE UNA PROMO: la base guarda el precio con el
    # descuento aplicado y la API despues devuelve el de lista. Medido el 2/12:
    # de los 4 saltos mas grandes, los 4 tenian descuento en la base
    # (VEA -55%: 9899,55 -> 21999; Jumbo -70%: 2487 -> 8290). No es que el
    # precio "cambio": se termino la oferta. Se marcan aparte para no confundir
    # frecuencia de cambios con vencimiento de promos.
    con = sqlite3.connect(DB)
    con_dto = 0
    for c in cam:
        r = con.execute("SELECT discount FROM store_prices WHERE ean=? AND store_id=?",
                        (c["ean"], c["store"])).fetchone()
        if r and r[0]:
            c["_tenia_dto"] = r[0]
            con_dto += 1
    con.close()

    print(f"\n  {'súper':<12} {'cambios':>8} {'subas':>7} {'bajas':>7} "
          f"{'mayor suba':>11} {'mayor baja':>11}")
    print("  " + "-" * 62)
    for sid in ORDEN:
        sub = por_super.get(sid) or []
        if not sub:
            continue
        difs = [((c["despues"] - c["antes"]) / c["antes"] * 100) for c in sub if c["antes"]]
        subas = sum(1 for d in difs if d > 0)
        print(f"  {NOMBRE.get(sid, sid):<12} {len(sub):>8} {subas:>7} {len(difs)-subas:>7} "
              f"{max(difs) if difs else 0:>10.1f}% {min(difs) if difs else 0:>10.1f}%")

    if con_dto:
        print(f"\n  De los {len(cam)} cambios, **{con_dto} son de productos que "
              f"tenian un descuento** en la base.")
        print("  Ojo: el precio guardado ya traia la promo aplicada, asi que una "
              "\"suba\" grande suele ser\n  el fin de la oferta, no un aumento real.")
        print("  Mirá la columna 'tenía' abajo: si dice un %, es vencimiento de promo.")

    # horas del dia en que cambian
    print("\n  A QUÉ HORA CAMBIAN")
    print(f"  {'súper':<12} {'primera':>9} {'última':>9}   horas con cambios")
    print("  " + "-" * 62)
    for sid in ORDEN:
        sub = por_super.get(sid) or []
        if not sub:
            continue
        hs = sorted({datetime.fromisoformat(c["ts"]).strftime("%H:%M") for c in sub})
        print(f"  {NOMBRE.get(sid, sid):<12} {hs[0]:>9} {hs[-1]:>9}   {', '.join(hs)}")

    # productos que cambian mas de una vez
    print("\n  ¿ALGÚN PRODUCTO CAMBIA MÁS DE UNA VEZ POR DÍA?")
    por_ean = defaultdict(list)
    for c in cam:
        por_ean[(c["store"], c["ean"])].append(c)
    repetidos = {k: v for k, v in por_ean.items() if len(v) > 1}
    if not repetidos:
        print("  Sí: el monitor va por su primera vuelta, todavía no hay repeticiones.")
        print(f"  Productos distintos que cambiaron al menos una vez: {len(por_ean)}")
    else:
        print(f"  {len(repetidos)} producto(s) cambiaron más de una vez:")
        for (sid, ean), v in sorted(repetidos.items(), key=lambda x: -len(x[1]))[:15]:
            print(f"    {NOMBRE.get(sid, sid):<10} {ean:<15} {len(v)} veces")


def listar(cam):
    if not cam:
        return
    print("\n" + "=" * 72)
    print("  TODOS LOS CAMBIOS")
    print("=" * 72)
    con = sqlite3.connect(DB)
    nombres = {}
    for c in cam[:400]:
        if c["ean"] not in nombres:
            r = con.execute("SELECT name FROM products WHERE ean=?", (c["ean"],)).fetchone()
            nombres[c["ean"]] = (r[0] if r else "")[:38]
    con.close()
    for c in cam[:400]:
        t = datetime.fromisoformat(c["ts"]).strftime("%d/%m %H:%M")
        d = (c["despues"] - c["antes"]) / c["antes"] * 100 if c["antes"] else 0
        flecha = "↑" if d > 0 else "↓"
        tenía = c.get("_tenia_dto") or ""
        marca = f" [tenía {tenía}]" if tenía else ""
        print(f"  {t}  {NOMBRE.get(c['store'], c['store']):<10} "
              f"{c['antes']:>10.2f} -> {c['despues']:>10.2f} {flecha}{abs(d):>5.1f}%"
              f"{marca}  {nombres.get(c['ean'], '')}")
    if len(cam) > 400:
        print(f"  ... y {len(cam) - 400} más")


def excel(cam):
    destino = DIR / "cambios.csv"
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        f.write("fecha,hora,supermercado,ean,precio_antes,precio_despues,diferencia_pct\n")
        for c in cam:
            dt = datetime.fromisoformat(c["ts"])
            d = (c["despues"] - c["antes"]) / c["antes"] * 100 if c["antes"] else 0
            f.write(f"{dt.strftime('%Y-%m-%d')},{dt.strftime('%H:%M')},"
                    f"{c['store']},{c['ean']},{c['antes']},{c['despues']},{d:.2f}\n")
    print(f"\n[OK] {destino}  ({len(cam)} cambios)")


def sospechosos(umbral=3.0, tope=400):
    """Productos con precios demasiado distintos entre supers (sección 59).

    Un mismo EAN puede estar en dos súpers con precios muy diferentes por dos
    motivos: error de EAN cruzado (dos productos distintos con el mismo código)
    o error de unidad (uno lo vende por kg y el otro por unidad). En los dos
    casos la comparación es falsa y ensucia la página.

    Se ordena por cuánto difiere. `umbral` es el factor entre el más caro y el
    más barato (3 = el caro vale el triple).
    """
    if not DB.exists():
        return []
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    filas = con.execute("""
        SELECT p.ean, p.name,
               MIN(sp.price) AS menor, MAX(sp.price) AS mayor,
               COUNT(DISTINCT sp.store_id) AS n
        FROM products p JOIN store_prices sp ON sp.ean = p.ean
        WHERE sp.available = 1 AND sp.price > 0 AND p.quarantine = 0
        GROUP BY p.ean
        HAVING n >= 2 AND menor > 0 AND mayor >= menor * ?
        ORDER BY (mayor * 1.0 / menor) DESC
        LIMIT ?
    """, (umbral, tope)).fetchall()
    salida = []
    for ean, nombre, menor, mayor, n in filas:
        precios = con.execute("""
            SELECT store_id, price FROM store_prices
            WHERE ean = ? AND available = 1 AND price > 0
            ORDER BY price ASC
        """, (ean,)).fetchall()
        salida.append({
            "ean": ean, "nombre": nombre or "(sin nombre)",
            "factor": round(mayor / menor, 1),
            "precios": [{"sid": s, "precio": pr} for s, pr in precios],
        })
    con.close()
    return salida


def html_sospechosos(items):
    """El panel, con la misma marca ✓/✗ que el visor de inválidos."""
    if not items:
        return "<h2>Posibles EAN cruzados</h2><p class='v'>ninguno</p>"
    filas = []
    for it in items:
        precios = " · ".join(
            f"<b>{NOMBRE.get(x['sid'], x['sid'])}</b> ${x['precio']:,.0f}"
            for x in it["precios"])
        filas.append(
            f"<tr data-ean='{it['ean']}'><td class='prod'>{it['nombre']}</td>"
            f"<td>{precios}</td>"
            f"<td class='n'><b>{it['factor']}x</b></td>"
            f"<td class='n'>"
            f"<button class='mk ok' onclick='marcarCruz(this,\"ok\")'>✓</button>"
            f"<button class='mk mal' onclick='marcarCruz(this,\"mal\")'>✗</button>"
            f"</td></tr>")
    return (f"<h2>Posibles EAN cruzados <small>{len(items)} productos</small></h2>"
            f"<p class='v'>El mismo código vale 3 veces más en un súper que en "
            f"otro. Abrí la ficha: si el precio alto corresponde a OTRO producto, "
            f"apretá ✗ (el EAN está cruzado). Si los dos son el mismo producto y "
            f"solo difieren de precio, ✓. Queda guardado en este navegador.</p>"
            f"<table><tr><th>producto</th><th>precio por súper</th>"
            f"<th class='n'>factor</th><th class='n'>revisar</th></tr>"
            f"{''.join(filas)}</table>")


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
        cab = "".join(f"<th class='n' style='border-bottom:3px solid {COLOR.get(e,'#999')}'>"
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
            f"<table class='heat'><tr><th>hora</th>{cab}<th class='n'>total</th></tr>"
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
 /* La cabecera tiene que alinearse con su columna. Antes TODAS quedaban a la
    izquierda y los numeros a la derecha: se veian 22 columnas corridas. */
 th.n, th.der{{text-align:right}}
 th.cen{{text-align:center}}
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
 /* Botones de marcar del panel de EAN cruzados. */
 button.mk{{border:1px solid #ddd;background:#fff;border-radius:4px;cursor:pointer;
   width:24px;height:22px;margin-left:2px}}
 button.mk.ok.sel{{background:#eaf7ee;border-color:#6bc48b;color:#0a6630;font-weight:700}}
 button.mk.mal.sel{{background:#fdecec;border-color:#e08b8b;color:#a02020;font-weight:700}}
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
 #grandes tbody tr{{cursor:pointer}}
 #grandes tbody tr:focus td{{outline:2px solid #06c;outline-offset:-2px}}
 #grandes .pt{{margin-right:8px}}
</style></head><body>
 <h1>Monitor de precios — MarketMax</h1>
  <div class="sub">Actualizado: <b>{ahora}</b> · {len(cam)} cambios registrados.
    Recargá esta página para ver lo nuevo.</div>
 <section id="grandes">
  <h2>Grandes cambios <small>desde el cambio anterior · variación porcentual</small></h2>
  <label>Variación mínima (%) <input id="umbral" type="number" min="0.1" step="any" value="50" style="font:inherit;width:100px;padding:4px 6px"></label>
  <p class="v" id="resumen-grandes"></p>
  <table><thead><tr><th>cuándo (Argentina)</th><th>producto</th><th>súper</th>
    <th class="n">precio anterior</th><th class="n">precio nuevo</th><th class="n">variación</th></tr></thead>
    <tbody id="lista-grandes"></tbody></table>
  <p class="v">Ordenado por magnitud de la variación (suba o baja). Tocá una fila para filtrar el detalle por ese súper y ese día. Un cambio grande puede ser fin de promoción, no un aumento permanente.</p>
 </section>

 <h2>Intervalo de espera <small>búsqueda binaria</small></h2>
 <table><tr><th>súper</th><th class='n'>espera actual</th><th class='n'>anterior</th>
   <th class='n'>consultas</th><th class='n'>cambios</th></tr>{''.join(filas_estado)}</table>
 <p class="v">Sin cambios → duplica la espera. Con cambios → mitad entre la
 actual y la anterior. Piso 1 h, techo 24 h.</p>

 {mapa_html}

 {html_sospechosos(sospechosos())}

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
// Marca de los posibles EAN cruzados (se guarda en este navegador).
const CRUZ = JSON.parse(localStorage.getItem('mm_ean_cruzado') || '{{}}');
function marcarCruz(btn, m) {{
  const ean = btn.closest('tr').dataset.ean;
  if (CRUZ[ean] === m) delete CRUZ[ean]; else CRUZ[ean] = m;
  localStorage.setItem('mm_ean_cruzado', JSON.stringify(CRUZ));
  pintarCruz();
}}
function pintarCruz() {{
  document.querySelectorAll('tr[data-ean]').forEach(tr => {{
    const m = CRUZ[tr.dataset.ean];
    tr.querySelectorAll('button.mk').forEach(b => b.classList.remove('sel'));
    if (m) {{
      const b = tr.querySelector('button.mk.' + m);
      if (b) b.classList.add('sel');
    }}
  }});
}}
pintarCruz();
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
      <th class='n'>antes</th>
      <th class='n'>después</th>
      <th class='n'>Δ</th></tr>${{filas}}</table>
      <div class='pag'>${{tot > 1 ? botones.join('') : ''}}
        ${{items.length > POR_PAG ? `<span>página ${{pag}} de ${{tot}}</span>` : ''}}</div>`
    : "<p class='vacio'>sin cambios en este rango</p>"}}`;
}}

let estado = {{dias:'7', desde:'', hasta:'', paginas:{{}}}};

function pintar() {{
  const items = D.cambios.filter(c => enRango(c, estado.dias, estado.desde, estado.hasta));
  const por = {{}};
  for (const c of items) {{
    if (!estado.super || c.store === estado.super) (por[c.store] = por[c.store] || []).push(c);
  }}
  const partes = [];
  for (const sid of D.orden) {{
    const lista = por[sid] || [];
    if (!lista.length) continue;
    partes.push(tablaSuper(sid, lista, estado.paginas[sid]));
  }}
  const alcance = estado.super ? `<p><button id="ver-todos-supers" style="font:inherit;padding:5px 12px;cursor:pointer">Ver todos los súper</button></p>` : '';
  document.getElementById('salida').innerHTML = partes.length
    ? alcance + partes.join('') : `<p class='vacio'>No hubo cambios en este rango de tiempo.</p>${{alcance}}`;
  document.getElementById('ver-todos-supers')?.addEventListener('click', () => {{
    estado.super = null; estado.paginas = {{}}; pintar();
  }});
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
    estado.dias = b.dataset.dias; estado.desde = ''; estado.hasta = ''; estado.paginas = {{}}; estado.super = null;
    pintar();
  }};
}}
 document.getElementById('aplicar').onclick = () => {{
  estado.dias = null;
  estado.desde = document.getElementById('d1').value;
  estado.hasta = document.getElementById('d2').value;
  estado.paginas = {{}};
  estado.super = null;
  for (const x of document.querySelectorAll('.tabs button[data-dias]')) x.classList.remove('on');
  pintar();
}};

// Grandes cambios respecto de la medición anterior, sin filtrar por sucursal.
function pintarGrandes() {{
  const raw = document.getElementById('umbral').value;
  const umbral = Number(raw);
  document.getElementById('umbral').setCustomValidity('');
  const items = raw === '' || !Number.isFinite(umbral) || umbral <= 0 ? [] : D.cambios
    .filter(c => c.antes > 0 && c.despues > 0)
    .map(c => ({{...c, variacion:(c.despues / c.antes - 1) * 100}}))
    .filter(c => Math.abs(c.variacion) >= umbral)
    .sort((a, b) => Math.abs(b.variacion) - Math.abs(a.variacion));
  if (raw !== '' && (!Number.isFinite(umbral) || umbral <= 0)) {{
    document.getElementById('umbral').setCustomValidity('Ingresá un porcentaje mayor que cero.');
  }}
  document.getElementById('resumen-grandes').textContent = `${{items.length}} cambios con variación de al menos ${{umbral}}% en los datos registrados.`;
  document.getElementById('lista-grandes').innerHTML = items.length ? items.map(c => {{
    const sube = c.variacion > 0;
    const d = fechaCambio(c);
    const dia = `${{d.getFullYear()}}-${{String(d.getMonth()+1).padStart(2,'0')}}-${{String(d.getDate()).padStart(2,'0')}}`;
    const detalle = c._tenia_dto ? ` <span class="dto">tenía ${{esc(c._tenia_dto)}}</span>` : '';
    const etiqueta = `${{ddmm(d)}} ${{D.nombre[c.store] || c.store}}, ${{c._nombre}}, de ${{pesos(c.antes)}} a ${{pesos(c.despues)}}, ${{c.variacion > 0 ? '+' : ''}}${{c.variacion.toFixed(1)}}%`;
    return `<tr tabindex="0" data-super="${{esc(c.store)}}" data-dia="${{dia}}" aria-label="${{esc(etiqueta)}}">
      <td class="m">${{ddmm(d)}}</td>
      <td class="prod" title="${{esc(c._nombre)}}">${{esc(c._nombre)}}${{detalle}}</td>
      <td><span class="pt" style="background:${{D.color[c.store] || '#999'}}">${{esc(D.nombre[c.store] || c.store)}}</span></td>
      <td class="n">${{pesos(c.antes)}}</td><td class="n">${{pesos(c.despues)}}</td>
      <td class="n ${{sube ? 'sube' : 'baja'}}">${{sube ? '+' : ''}}${{c.variacion.toFixed(1)}}%</td></tr>`;
  }}).join('') : '<tr><td colspan="6" class="vacio">Sin cambios que alcancen ese umbral.</td></tr>';
  for (const tr of document.querySelectorAll('#lista-grandes tr[data-super]')) {{
    const filtrar = () => {{
      estado.dias = null; estado.desde = tr.dataset.dia; estado.hasta = tr.dataset.dia;
      estado.super = tr.dataset.super; estado.paginas = {{}};
      document.getElementById('d1').value = estado.desde;
      document.getElementById('d2').value = estado.hasta;
      for (const x of document.querySelectorAll('.tabs button[data-dias]')) x.classList.remove('on');
      pintar();
      document.querySelector('#salida').scrollIntoView();
    }};
    tr.onclick = filtrar;
    tr.onkeydown = e => {{ if (e.key === 'Enter' || e.key === ' ') {{ e.preventDefault(); filtrar(); }} }};
  }}
}}
document.getElementById('umbral').addEventListener('input', pintarGrandes);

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
      <th class='n'>nuestro</th>
      <th class='n'>SEPA</th>
      <th class='n'>dif</th></tr>${{filas}}</table>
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
pintarGrandes();
tablaSepa();
</script>
</body></html>"""

    destino = DIR / "monitor.html"
    destino.write_text(doc, encoding="utf-8")
    print(f"\n[OK] {destino}  ({destino.stat().st_size/1024:.0f} KB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cambios", action="store_true", help="listar todos")
    ap.add_argument("--csv", action="store_true", help="exportar a Excel")
    ap.add_argument("--html", action="store_true", help="generar monitor.html")
    ap.add_argument("--dias", type=int, default=None,
                    help="el mapa horario cuenta solo los ultimos N dias (ej 1, 7, 30)")
    ap.add_argument("--sepa", action="store_true", help="listar los que no coinciden con SEPA")
    a = ap.parse_args()

    est, cam = cargar()
    if a.html:
        html(est, cam, dias=a.dias)
        return
    resumen(est, cam)

    # ---- mapa horario ----
    etiquetas = [s for s in ORDEN if any(c["store"] == s for c in cam)]
    if etiquetas:
        cuentas = {e: mapa_horario(cam, a.dias, e) for e in etiquetas}
        rango = f"últimos {a.dias} día(s)" if a.dias else "todo lo medido"
        print(f"\n  CAMBIOS POR HORA DEL DÍA (hora de Argentina, {rango})")
        for ln in tabla(cuentas, etiquetas):
            print(ln)

    # ---- SEPA ----
    seg = sepa_en_monitor(cam)
    print(f"\n  PRODUCTOS QUE NO COINCIDEN CON SEPA: {len(seg)}")
    if seg:
        print("  (en la página ya no se muestra el \"!\": se ven acá)")
        if a.sepa:
            for x in seg[:200]:
                psep, pnro = x["sepa"] or 0, x["nuestro"] or 0
                dif = ((pnro - psep) / psep * 100) if psep else 0
                print(f"    {NOMBRE.get(x['store'], x['store']):<10} {x['ean']:<15} "
                      f"nuestro={pnro:>9.2f} sepa={psep:>9.2f} {dif:>+7.1f}%  "
                      f"{x['nombre'][:34]}")
        else:
            print("    (usá --sepa para ver la lista)")
    if a.csv:
        excel(cam)
    if a.cambios:
        listar(cam)


if __name__ == "__main__":
    main()
