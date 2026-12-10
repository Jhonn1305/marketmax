// MarketMax - MODO LOCAL
//
// Se carga SOLO cuando la pagina viene del paquete (no hay servidor Node).
// Su único trabajo: que la misma pagina de siempre funcione leyendo
// `datos.json` en vez de llamar a la API.
//
// Cómo: se intercepta window.fetch UNA vez. Si la URL es de la API conocida,
// se responde desde el archivo. Si no, se deja pasar.
//
// Lo que NO se puede hacer en modo local, y se responde con un error explícito
// (nunca con datos falsos):
//   - precios en vivo / stock real de Carrefour (eso necesita su sesión)
//   - login contra el servidor: el perfil ya viene en el paquete
//   - guardar compras y reportes: no hay dónde
//
// Los cambios que hace la persona (favoritos, listas, campanita) se guardan en
// localStorage y se pueden exportar para mandárselos a quien arma el paquete.
(function () {
  'use strict';

  var DATOS = null;
  var PERFIL = null;          // nombre del perfil que se está usando
  var cargado = cargar();

  // Claves de localStorage donde vive lo que la persona edita.
  var K_FAV = 'mm_local_favoritos';      // {ean: list_name}
  var K_ALERTAS = 'mm_local_alertas';    // [ean]
  var K_PERFIL = 'mm_local_perfil';      // nombre de perfil elegido

  function cargar() {
    return fetch('/datos.json', { cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) throw new Error('datos.json no encontrado');
        return r.json();
      })
      .then(function (d) {
        DATOS = d;
        // Quien arma el paquete puede fijar el perfil con `perfil_preferido`
        // (build_paquete.py lo escribe). Si no, se elige el perfil con MAS
        // datos: abrir con el usuario vacio mostraba el inventario en blanco.
        var preferido = d.perfil_preferido;
        var guardado = localStorage.getItem(K_PERFIL);
        PERFIL = guardado && d.perfiles[guardado]
          ? guardado
          : (preferido && d.perfiles[preferido] ? preferido : null) ||
            Object.keys(d.perfiles).sort(function (a, b) {
              return (d.perfiles[b].listas || []).length -
                     (d.perfiles[a].listas || []).length;
            })[0] || null;
        sembrarDesdePaquete();
        return d;
      });
  }

  // La primera vez que se abre, el perfil del paquete pasa a localStorage.
  // Después manda localStorage: lo que la persona cambió no se pisa nunca con
  // lo que trae el paquete nuevo.
  //
  // OJO: `localStorage.getItem(K_FAV) === null` NO sirve como "primera vez".
  // La pagina puede haber guardado ya un objeto vacio en una corrida anterior
  // (o el mismo dia), y entonces el perfil del paquete no se sembraria nunca.
  // La marca real es una clave aparte: 'mm_local_sembrado'.
  function sembrarDesdePaquete() {
    if (localStorage.getItem('mm_local_sembrado') === '1') return;
    var p = PERFIL ? DATOS.perfiles[PERFIL] : null;
    if (!p) return;

    var fav = {};
    for (var i = 0; i < p.listas.length; i++) {
      fav[p.listas[i].ean] = p.listas[i].list_name || 'Favoritos';
    }
    localStorage.setItem(K_FAV, JSON.stringify(fav));

    var al = (p.alertas || []).filter(function (a) { return a.activo; })
      .map(function (a) { return a.ean; });
    localStorage.setItem(K_ALERTAS, JSON.stringify(al));

    localStorage.setItem('mm_local_sembrado', '1');
  }

  function favs() {
    try { return JSON.parse(localStorage.getItem(K_FAV) || '{}'); } catch (e) { return {}; }
  }
  function alertas() {
    try { return JSON.parse(localStorage.getItem(K_ALERTAS) || '[]'); } catch (e) { return []; }
  }
  function guardarFavs(o) { localStorage.setItem(K_FAV, JSON.stringify(o)); }

  // --- Sucursales por localidad (vienen en el paquete) ---
  // Misma forma que responde el servidor en /api/sucursales/:localidad.
  function sucursalesDe(pedida) {
    var plano = function (t) {
      return String(t || '').toLowerCase()
        .normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
    };
    var S = DATOS.sucursales;
    if (!S) return { error: 'sin sucursales en el paquete' };
    var loc = (S.localidades || []).filter(function (l) {
      return plano(l) === plano(pedida);
    })[0];
    if (!loc) return { error: 'localidad desconocida', localidades: S.localidades || [] };
    var zonaNombre = (S.vea && S.vea.por_localidad && S.vea.por_localidad[loc] || {}).zona;
    var zona = zonaNombre && S.vea.zonas ? S.vea.zonas[zonaNombre] : null;
    var misma = function (sup) {
      var lista = (S[sup] && S[sup].sucursales) || [];
      return lista.filter(function (x) { return plano(x.localidad) === plano(loc); });
    };
    return {
      localidad: loc,
      vea: {
        filtra_precio: Boolean(S.vea && S.vea.filtra_precio),
        zona: zonaNombre || null,
        seller: (zona && zona.seller) || null,
        puntos: ((zona && zona.puntos) || []).map(function (p) { return p.nombre; })
      },
      carrefour: { filtra_precio: false, sucursales: misma('carrefour') },
      jumbo: { filtra_precio: false, sucursales: misma('jumbo') },
      coto: { filtra_precio: false, sucursales: misma('coto') },
      atomo: { filtra_precio: false, sucursales: misma('atomo') }
    };
  }

  function guardarAlertas(a) { localStorage.setItem(K_ALERTAS, JSON.stringify(a)); }

  function json(obj, status) {
    return new Response(JSON.stringify(obj), {
      status: status || 200,
      headers: { 'Content-Type': 'application/json' },
    });
  }

  function noDisponible(que) {
    return json({
      error: que + ' no está disponible sin conexión con la base. ' +
             'Esta función necesita el servidor.',
    }, 503);
  }

  // ----------------------------------------------------------- búsqueda
  // Igual que el servidor: sin tildes, todas las palabras en cualquier orden.
  function sinTildes(s) {
    return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  }

  function buscar(q) {
    var limpia = sinTildes(q).trim();
    if (!limpia) return null;
    var partes = limpia.split(/[^a-z0-9]+/).filter(Boolean);
    if (!partes.length) return null;
    var frase = limpia.replace(/[^a-z0-9]+/g, ' ').trim();
    var out = [];
    for (var i = 0; i < DATOS.productos.length; i++) {
      var p = DATOS.productos[i];
      var nombre = sinTildes(p.name);
      var marca = sinTildes(p.brand);
      // El EAN se busca tal cual: pegar un código de barras encuentra ese y solo ese.
      if (partes.length === 1 && partes[0] === String(p.ean)) {
        out.push({ p: p, puntos: 6000 });
        continue;
      }
      var ok = true, puntos = 1000;
      for (var j = 0; j < partes.length; j++) {
        var t = partes[j];
        if (nombre.indexOf(t) === -1 && marca.indexOf(t) === -1) { ok = false; break; }
      }
      if (!ok) continue;
      if (nombre === frase) puntos += 1000;
      else if (nombre.indexOf(frase) === 0) puntos += 500;
      else if (nombre.indexOf(frase) !== -1) puntos += 250;
      if (nombre.indexOf(partes[0]) === 0) puntos += 60;
      puntos -= Math.min(nombre.length, 200) / 10;
      out.push({ p: p, puntos: puntos });
    }
    out.sort(function (a, b) { return b.puntos - a.puntos; });
    return out;
  }

  // ------------------------------------------------------- /api/products
  // El servidor aplica los filtros de vista SOLO cuando no hay busqueda: al
  // buscar, la persona quiere ver el producto, no que el filtro lo esconda.
  // Aca se hace igual.
  function productos(params) {
    var eans = params.get('eans');
    var q = params.get('q');
    var cat = params.get('cat');
    var vista = params.get('vista') || 'diff';
    var mindif = parseInt(params.get('mindif') || '0', 10);
    var limite = parseInt(params.get('limit') || '50', 10);
    var offset = parseInt(params.get('offset') || '0', 10);

    var lista;
    if (eans) {
      var set = {};
      var partesEan = eans.split(',');
      for (var i = 0; i < partesEan.length; i++) set[partesEan[i]] = 1;
      lista = DATOS.productos.filter(function (p) { return set[p.ean]; });
    } else if (q) {
      var res = buscar(q);
      lista = res ? res.map(function (x) { return x.p; }) : [];
    } else {
      lista = DATOS.productos.slice();
    }

    if (cat) {
      var c = sinTildes(cat);
      lista = lista.filter(function (p) { return sinTildes(p.cats).indexOf(c) !== -1; });
    }

    // La vista se aplica SOLO si no hay ni busqueda ni eans fijados. Si no,
    // escribir "leche" devolveria los 9.489 comparables de siempre y no lo que
    // la persona busco.
    if (!q && !eans) {
      if (vista === 'diff') {
        lista = lista.filter(function (p) {
          return p.n_supers >= 2 && p.mayor > 0 &&
            (1 - p.menor / p.mayor) * 100 >= mindif;
        });
        lista.sort(function (a, b) { return (1 - a.menor / a.mayor) - (1 - b.menor / b.mayor); });
      } else if (vista === 'tie') {
        lista = lista.filter(function (p) { return p.n_supers >= 2 && p.menor === p.mayor; });
      } else if (vista === 'excl') {
        lista = lista.filter(function (p) { return p.n_supers === 1; });
      } else if (vista === 'caida') {
        lista = lista.filter(function (p) { return caidaDe(p.ean) > 0; });
        lista.sort(function (a, b) { return caidaDe(b.ean) - caidaDe(a.ean); });
      }
    }

    var total = lista.length;
    var pagina = lista.slice(offset, offset + limite);
    var rows = pagina.map(function (p) {
      var precios = DATOS.precios[p.ean] || {};
      // `winner` es lo que la tabla usa para pintar el precio. Sin esto, la
      // columna MENOR PRECIO sale en "-" aunque el precio exista (fue el bug
      // de la primera version del modo local).
      var win = ganador(precios);
      return {
        ean: p.ean, name: p.name, brand: p.brand, cats: p.cats,
        price: p.menor, prices: precios, winner: win,
        n_supers: p.n_supers, quarantine: p.quarantine,
        quarantine_reason: p.quarantine_reason,
      };
    });
    return { total: total, rows: rows, offset: offset, limit: limite };
  }

  // Super que gana: el mas barato con stock.
  //
  // `difference` se mide contra el MAS CARO con stock, no contra el siguiente.
  // Asi lo hace el servidor (ver ganador() en server.js) y es lo que muestra la
  // columna DIFERENCIA: "en el peor super te saldria X% mas".
  function ganador(precios) {
    var conStock = [];
    for (var s in precios) {
      var v = precios[s];
      if (v && v.available === 1 && v.price > 0) conStock.push([s, v]);
    }
    if (!conStock.length) return null;
    conStock.sort(function (a, b) { return a[1].price - b[1].price; });

    var ganadorId = conStock[0][0];
    var mejor = conStock[0][1];
    var max = 0;
    for (var i = 0; i < conStock.length; i++) {
      if (conStock[i][1].price > max) max = conStock[i][1].price;
    }
    return {
      store_id: ganadorId,
      price: mejor.price,
      // El descuento del super que gana: la tabla lo muestra como "15%Dto" al
      // lado del precio. Sin este campo la etiqueta no aparece.
      discount: mejor.discount != null ? mejor.discount : null,
      n_supers: conStock.length,
      difference: conStock.length > 1 && max > 0 ? (max - mejor.price) / max : 0,
    };
  }

  function caidaDe(ean) {
    var h = DATOS.historial[ean];
    if (!h) return 0;
    var fechas = Object.keys(h).sort();
    if (fechas.length < 2) return 0;
    var max = 0, ultimo = 0;
    for (var i = 0; i < fechas.length; i++) {
      for (var s in h[fechas[i]]) {
        var v = h[fechas[i]][s];
        if (v > max) max = v;
        if (i === fechas.length - 1 && v > 0 && (ultimo === 0 || v < ultimo)) ultimo = v;
      }
    }
    return max > 0 && ultimo > 0 && ultimo < max ? 1 - ultimo / max : 0;
  }

  // ----------------------------------------------------------- watchlist
  function watchlist() {
    var f = favs();
    return Object.keys(f).map(function (ean) {
      var p = DATOS.productos.find(function (x) { return x.ean === ean; }) || {};
      return {
        ean: ean, list_name: f[ean], note: null, created_at: null,
        name: p.name || null, brand: p.brand || null,
        prices: DATOS.precios[ean] || {},
      };
    });
  }

  // -------------------------------------------------------------- router
  function responder(url, metodo, cuerpo) {
    var u = new URL(url, location.origin);
    var ruta = u.pathname;
    var params = u.searchParams;

    if (ruta === '/api/products') return json(productos(params));

    if (ruta === '/api/stats') {
      var conPrecio = DATOS.productos.length;
      var comparables = DATOS.productos.filter(function (p) { return p.n_supers >= 2; }).length;
      return json({
        total: conPrecio, comparables: comparables,
        updated_at: DATOS.fecha_datos,
        stores: DATOS.supers,
        modo: 'local',
      });
    }

    if (ruta === '/api/stores') return json(DATOS.supers);
    // --- Sucursales y localidades ---
    // Vienen en el paquete (build_paquete.py copia sucursales.json adentro).
    // Si el paquete es viejo y no las trae, se responde 404 y la pagina
    // simplemente no muestra el selector.
    if (ruta === '/api/localidades') {
      if (!DATOS.localidades) return json({ localidades: [], por_defecto: null });
      return json({
        localidades: DATOS.localidades,
        por_defecto: 'Mendoza Capital'
      });
    }
    if (ruta.indexOf('/api/sucursales/') === 0) {
      var pedida = decodeURIComponent(ruta.slice('/api/sucursales/'.length));
      return json(sucursalesDe(pedida));
    }
    // Fecha de actualizacion por super. Sale del paquete (`actualizacion`, que
    // arma build_paquete.py). Paquetes viejos no la traen: se responde con un
    // objeto vacio y la pagina simplemente no muestra la fecha.
    if (ruta === '/api/actualizacion') {
      return json({
        fecha_datos: DATOS.fecha_datos || null,
        supers: DATOS.actualizacion || {}
      });
    }

    // SEPA certifica precios contra la API oficial. Sin servidor no hay con que
    // comparar: se responde vacio y la tabla no muestra el badge "!".
    // Un objeto vacio es la respuesta correcta, no un error.
    if (ruta.indexOf('/api/sepa/') === 0) return json({});

    if (ruta === '/api/categories') {
      var cats = {};
      DATOS.productos.forEach(function (p) {
        String(p.cats || '').split(/[,;]/).forEach(function (c) {
          c = c.trim();
          if (c) cats[c] = (cats[c] || 0) + 1;
        });
      });
      // Mismo formato que el servidor: [[nombre, cantidad], ...]
      return json(Object.keys(cats).sort().map(function (c) {
        return [c, cats[c]];
      }));
    }

    if (ruta === '/api/health') {
      var h = {};
      DATOS.supers.forEach(function (s) { h[s.id] = { ok: true, modo: 'local' }; });
      return json(h);
    }

    if (ruta === '/api/me') return json({ username: PERFIL, modo: 'local' });

    // --- watchlist: los cambios quedan en esta PC ---
    if (ruta === '/api/watchlist' && metodo === 'GET') return json(watchlist());
    if (ruta === '/api/watchlist' && metodo === 'POST') {
      var f = favs();
      f[cuerpo.ean] = cuerpo.list_name || 'Favoritos';
      guardarFavs(f);
      return json({ success: true, local: true });
    }
    if (ruta.indexOf('/api/watchlist/') === 0 && metodo === 'DELETE') {
      var ean = decodeURIComponent(ruta.split('/').pop());
      var g = favs();
      delete g[ean];
      guardarFavs(g);
      return json({ success: true, local: true });
    }

    // --- campanita ---
    if (ruta === '/api/alertas' && metodo === 'GET') {
      var a = alertas();
      return json({
        eans: a,
        filas: a.map(function (e) {
          var p = DATOS.productos.find(function (x) { return x.ean === e; }) || {};
          return { ean: e, activo: 1, umbral_pct: 5, dias_freno: 7, name: p.name || null };
        }),
      });
    }
    if (ruta === '/api/alertas' && metodo === 'POST') {
      var al = alertas();
      if (al.indexOf(cuerpo.ean) === -1) al.push(cuerpo.ean);
      guardarAlertas(al);
      return json({ success: true, local: true, activo: true });
    }
    if (ruta.indexOf('/api/alertas/') === 0 && metodo === 'DELETE') {
      var e2 = decodeURIComponent(ruta.split('/').pop());
      guardarAlertas(alertas().filter(function (x) { return x !== e2; }));
      return json({ success: true, local: true });
    }

    // --- lo que avisaria hoy: misma regla que el servidor ---
    if (ruta === '/api/alertas/pendientes') {
      var fechas = Object.keys(DATOS.historial);
      var items = [];
      alertas().forEach(function (ean) {
        var h = DATOS.historial[ean];
        var precios = DATOS.precios[ean];
        if (!precios) return;
        var mejor = null;
        for (var s in precios) {
          var v = precios[s];
          if (v.available === 1 && v.price > 0 && (!mejor || v.price < mejor.price)) {
            mejor = { price: v.price, super: s, discount: v.discount };
          }
        }
        if (!mejor) return;
        var antes = null;
        if (h) {
          var fs = Object.keys(h).sort();
          var ultima = fs[fs.length - 1];
          var previa = fs[fs.length - 2];
          if (previa && h[previa][mejor.super]) antes = h[previa][mejor.super];
        }
        var pct = antes ? (1 - mejor.price / antes) * 100 : null;
        var hayBaja = pct !== null && pct >= 5;
        var hayPromo = !!mejor.discount;
        if (!hayBaja && !hayPromo) return;
        var p = DATOS.productos.find(function (x) { return x.ean === ean; }) || {};
        items.push({
          ean: ean, nombre: p.name || null, motivo: hayBaja ? 'baja' : 'promo',
          store_id: mejor.super, precio: mejor.price, precio_antes: antes,
          pct: pct === null ? null : Math.round(pct * 10) / 10,
          etiqueta: mejor.discount || null, comparacion_vieja: !antes,
        });
      });
      return json({
        total: items.length, dia: DATOS.fecha_datos,
        foto_anterior: null, dias_sin_foto: 0, items: items, modo: 'local',
      });
    }

    // --- historial para el grafico "Ver mas" ---
    if (ruta === '/api/history') {
      var e3 = params.get('ean');
      return json(DATOS.historial[e3] || {});
    }

    // --- sin servidor no hay carrito real ni escrituras ---
    if (ruta === '/api/cart/calcular') {
      return json({ error: 'El cálculo del carrito necesita el servidor. ' +
                           'En esta PC los precios son los del último paquete.',
                   local: true, sin_datos: true, detalle: [], total: 0 }, 503);
    }
    if (ruta === '/api/login' || ruta === '/api/register' || ruta === '/api/acceso' ||
        ruta === '/api/logout') {
      return json({ error: 'En esta PC no hace falta ingresar: tu perfil ya está cargado.',
                    local: true }, 200);
    }
    if (ruta === '/api/manual_product' || ruta === '/api/report' ||
        ruta === '/api/save_purchase') {
      return noDisponible('Guardar en la base');
    }

    return null;   // no la manejamos nosotros: se deja pasar
  }

  // ------------------------------------------------ interceptor de fetch
  var fetchOriginal = window.fetch.bind(window);
  window.fetch = function (entrada, init) {
    var url = typeof entrada === 'string' ? entrada : entrada.url;
    var metodo = ((init && init.method) || (entrada && entrada.method) || 'GET').toUpperCase();

    // Solo se intercepta la API propia. Todo lo demas (el CDN de chart.js,
    // datos.json) sigue su camino normal.
    if (!/\/api\//.test(url)) return fetchOriginal(entrada, init);

    var cuerpo = {};
    if (init && init.body) {
      try { cuerpo = JSON.parse(init.body); } catch (e) { cuerpo = {}; }
    }

    return cargado.then(function () {
      var resp = responder(url, metodo, cuerpo);
      return resp || fetchOriginal(entrada, init);
    });
  };

  // Marca la pagina para que el CSS pueda avisar que es un paquete.
  window.MM_MODO = 'local';
  cargado.then(function (d) {
    // El token ya lo sembro el <script> del index.html ANTES de que arranque
    // el script principal (si no, la pantalla de ingreso aparecia primero).
    // Aca solo se completa el nombre del perfil, que recien se conoce ahora.
    if (localStorage.getItem('marketmax_user') === 'local' && PERFIL) {
      localStorage.setItem('marketmax_user', PERFIL);
    }
    var modal = document.getElementById('auth-modal');
    if (modal && modal.open) modal.close();

    document.documentElement.setAttribute('data-modo', 'local');
    var v = document.getElementById('mm-aviso-local');
    if (v) {
      v.style.display = 'flex';
      v.textContent = 'Datos del ' + d.fecha_datos + ' · Modo local (sin servidor)';
    }
  }).catch(function (e) {
    console.error('[MarketMax local]', e);
  });
})();
