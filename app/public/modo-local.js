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

  // Claves de localStorage donde vive lo que la persona edita.
  //
  // OJO CON EL ORDEN: tienen que estar declaradas ANTES de `var cargado =
  // cargar()`. Con `var` la declaración se hoistea pero la ASIGNACIÓN no:
  // `cargar()` (con los datos embebidos) llama a `usarDatos` SINCRÓNICAMENTE,
  // y allí `sembrarDesdePaquete()` usaba K_FAV/K_ALERTAS, que todavía valían
  // `undefined` -> se guardaba `localStorage["undefined"]` y los favoritos del
  // perfil no se sembraban nunca (medido: favs=0, setItem(undefined, ...)).
  var K_FAV = 'mm_local_favoritos';      // {ean: list_name}
  var K_ALERTAS = 'mm_local_alertas';    // [ean]
  var K_PERFIL = 'mm_local_perfil';      // nombre de perfil elegido
  // Gestionar (seccion 49). Todo esto vive en ESTA PC, igual que los favoritos.
  var K_MANUALES = 'mm_local_manuales';  // [ {ean, store_id, producto_ean, price, nombre, marca, creado} ]
  var K_LOCALES = 'mm_local_locales';    // [ {id, nombre, color, en_compra} ]
  var K_CONFIG = 'mm_local_config';      // {en_rankings, en_comparaciones, ocultos}
  var K_COMPRAS = 'mm_local_compras';    // historial de compras (lista)
  var K_BANDEJA = 'mm_local_bandeja';    // productos comprados sin clasificar

  var cargado = cargar();

  function cargar() {
    // DATOS EMBEBIDOS (version sin puerto, seccion 52).
    // `armar_paquete.py --html` deja los datos dentro de un <script> con
    // id="mm-datos". Un HTML abierto como archivo (file://) NO puede leer un
    // JSON con fetch: el navegador lo bloquea por seguridad. Pero un <script>
    // embebido si se ejecuta. Asi el archivo abre solo, sin servidor y sin
    // puerto, que es lo que se queria para la PC de mama.
    var embebido = document.getElementById('mm-datos');
    if (embebido) {
      try {
        return Promise.resolve(usarDatos(JSON.parse(embebido.textContent)));
      } catch (e) {
        return Promise.reject(new Error('datos embebidos ilegibles: ' + e.message));
      }
    }
    return fetch('/datos.json', { cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) throw new Error('datos.json no encontrado');
        return r.json();
      })
      .then(usarDatos);
  }

  function usarDatos(d) {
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

  // Un producto manual inventado (no del catalogo) con la misma forma que un
  // producto de DATOS.productos, para que el resto del codigo no distinga.
  function manualComoProducto(m) {
    return {
      ean: m.ean,
      name: m.nombre || 'Producto manual',
      brand: m.marca || '',
      cats: '[]',
      menor: m.price, mayor: m.price, n_supers: 1,
      quarantine: 0, quarantine_reason: null,
      manual_inventado: true,
    };
  }

  // Busca los manuales inventados con las mismas reglas que buscar().
  // Solo nombre/marca/EAN: no tienen categoria.
  function buscarManuales(q) {
    var limpia = sinTildes(q).trim();
    if (!limpia) return [];
    var partes = limpia.split(/[^a-z0-9]+/).filter(Boolean);
    if (!partes.length) return [];
    var frase = limpia.replace(/[^a-z0-9]+/g, ' ').trim();
    var out = [];
    manualesLista().forEach(function (m) {
      if (m.producto_ean) return;               // los del catalogo ya estan
      var nombre = sinTildes(m.nombre || '');
      var marca = sinTildes(m.marca || '');
      if (partes.length === 1 && partes[0] === String(m.ean)) {
        out.push(manualComoProducto(m));
        return;
      }
      var ok = true, puntos = 1000;
      for (var j = 0; j < partes.length; j++) {
        var t = partes[j];
        if (nombre.indexOf(t) === -1 && marca.indexOf(t) === -1) { ok = false; break; }
      }
      if (!ok) return;
      if (nombre === frase) puntos += 1000;
      else if (nombre.indexOf(frase) === 0) puntos += 500;
      else if (nombre.indexOf(frase) !== -1) puntos += 250;
      if (nombre.indexOf(partes[0]) === 0) puntos += 60;
      puntos -= Math.min(nombre.length, 200) / 10;
      out.push(manualComoProducto(m));
    });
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
      // Los manuales inventados NO vienen en DATOS.productos: se agregan
      // aparte para que una lista del inventario o el carrito los encuentre.
      var manualesEans = manualesLista();
      for (var ie = 0; ie < manualesEans.length; ie++) {
        var me = manualesEans[ie];
        if (!me.producto_ean && set[me.ean] &&
            !lista.some(function (y) { return y.ean === me.ean; })) {
          lista.push(manualComoProducto(me));
        }
      }
    } else if (q) {
      var res = buscar(q);
      lista = res ? res.map(function (x) { return x.p; }) : [];
      // La busqueda del catalogo no ve los productos inventados: se buscan
      // aca con las mismas reglas y se suman al final de los resultados.
      lista = lista.concat(buscarManuales(q));
    } else {
      lista = DATOS.productos.slice();
      // En la vista general tambien van los manuales inventados (los precios
      // manuales se pegan en `rows` mas abajo; esto es por si es un producto
      // que NO esta en el catalogo y no tiene ningun precio de los supers).
      var inventados = manualesLista();
      for (var iv = 0; iv < inventados.length; iv++) {
        var mi = inventados[iv];
        if (!mi.producto_ean && !lista.some(function (y) { return y.ean === mi.ean; })) {
          lista.push(manualComoProducto(mi));
        }
      }
    }

    if (cat) {
      // Filtro por la categoria RAIZ, con la misma regla que /api/categories:
      // se parsea el JSON de `p.cats`, se toma la ultima y se le sacan las
      // barras. Antes se hacia `sinTildes(p.cats).indexOf(cat)` sobre el texto
      // JSON entero: buscar "Almacén" encontraba el producto por casualidad
      // (la palabra esta adentro del string), pero cualquier categoria cuyas
      // barras o coma no coincidieran no filtraba nada. Ademas la comparacion
      // era por SUBCADENA, asi que "Vinos" traia tambien "Vinagres".
      var c = sinTildes(cat).toLowerCase();
      lista = lista.filter(function (p) {
        return sinTildes(raizDeCats(p.cats)).toLowerCase() === c;
      });
    }

    // La vista se aplica SOLO si no hay ni busqueda ni eans fijados. Si no,
    // escribir "leche" devolveria los 9.489 comparables de siempre y no lo que
    // la persona busco.
    //
    // OJO CON EL ORDEN: el servidor ordena por DIFERENCIA DESCENDENTE (la
    // diferencia mas grande arriba, en server.js: `orden = difExpr DESC`). Aca
    // estaba ASCENDENTE, asi que la lista arrancaba con los 572 productos donde
    // los supers tienen EXACTAMENTE el mismo precio: diferencia 0, ningun super
    // mas barato, ninguna columna pintada de verde. Se veia como "no hay
    // diferencias" aunque hubiera 9.903 con precio distinto. Mismo criterio que
    // el servidor o el modo local miente.
    if (!q && !eans) {
      if (vista === 'diff') {
        lista = lista.filter(function (p) {
          return p.n_supers >= 2 && p.mayor > 0 && p.mayor > p.menor &&
            (1 - p.menor / p.mayor) * 100 >= mindif;
        });
        lista.sort(function (a, b) { return difDe(b) - difDe(a); });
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
    var cfg = config();
    // Los manuales de esta PC se suman como un precio mas, igual que en el
    // servidor. `ocultos` los saca de todo; `en_comparaciones` los saca del
    // calculo del ganador y la diferencia, pero los sigue mostrando.
    var todos = manualesLista();
    if (cfg.ocultos) {
      var conManual = {};
      for (var j = 0; j < todos.length; j++) conManual[todos[j].ean] = 1;
      pagina = pagina.filter(function (p) { return !conManual[p.ean]; });
      total = pagina.length;
    }
    // Por ean, para no recorrer la lista entera por cada fila.
    var porEan = {};
    for (var k = 0; k < todos.length; k++) {
      var mn = todos[k];
      (porEan[mn.ean] = porEan[mn.ean] || []).push(mn);
    }

    var rows = pagina.map(function (p) {
      // OJO CON EL SWITCH "Mostrar en comparaciones" (seccion 49).
      //
      // ANTES estana asi: `precios` (lo que va a la pagina) recibia SIEMPRE el
      // precio manual y `paraComparar` (lo que decide el ganador) recibia el
      // manual solo si el switch estaba prendido. Pero la tabla arma el color
      // de fila, el semaforo y la columna Diferencia con `precios`, NO con el
      // ganador: con el switch APAGADO el producto seguia saliendo con el
      // precio de COTO, pintado de COTO y con "Diferencia" (el sintoma que
      // reportó Juan; el servidor lo hace bien: excluye el manual de la CTE de
      // precios via `sinManualCte`).
      //
      // Ahora, con `en_comparaciones` apagado, el precio manual NO se mete en
      // `precios`. El producto en si sigue estando (si es del catalogo, con el
      // precio del super que ya trae; si es inventado, con su unico precio
      // manual y un `winner` que no compara contra nada: difference 0, color
      // neutro y Diferencia "-").
      var precios = Object.assign({}, DATOS.precios[p.ean] || {});
      var paraComparar = Object.assign({}, precios);
      var mios = porEan[p.ean] || [];
      for (var k2 = 0; k2 < mios.length; k2++) {
        var m2 = mios[k2];
        if (cfg.en_comparaciones) {
          precios[m2.store_id] = {
            price: m2.price, unit_price: m2.price, link: null,
            available: 1, discount: null, manual: true,
          };
          paraComparar[m2.store_id] = { price: m2.price, available: 1 };
        }
      }
      // `winner` es lo que la tabla usa para pintar el precio. Sin esto, la
      // columna MENOR PRECIO sale en "-" aunque el precio exista (fue el bug
      // de la primera version del modo local).
      var win = ganador(paraComparar);
      // Si los manuales estan fuera de las comparaciones y el producto NO
      // tiene ningun precio de los supers (es inventado), `win` queda null y
      // la fila mostraria "-" en Menor Precio aunque el producto ESTA en la
      // lista. Se usa su propio precio, pero SIN comparar (n_supers 1 -> la
      // tabla no pinta color de super ni Diferencia).
      if (!win) {
        for (var k3 = 0; k3 < mios.length; k3++) {
          win = { store_id: null, price: mios[k3].price, discount: null,
                  n_supers: 1, difference: 0, manual_no_comparado: true };
          break;
        }
      }
      return {
        ean: p.ean, name: p.name, brand: p.brand, cats: p.cats,
        price: p.menor, prices: precios, winner: win,
        // `dif` es el campo que el servidor devuelve y el que la tabla usa
        // para la columna DIFERENCIA. Faltaba: la tabla no tenia de donde
        // sacarla y la columna quedaba vacia en todas las filas.
        dif: difDe(p),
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

  // Categoria RAIZ de un producto.
  //
  // `cats` NO tiene una sola forma en la base. Medido sobre 50.323 productos:
  //   35.689  ANIDADA  '[["/Almacén/Desayuno/Mermeladas/", "/Almacén/Desayuno/", "/Almacén/"]]'
  //   11.479  PLANA    '["/Perfumería/Cuidado Capilar/Shampoo/", ..., "/Perfumería/"]'
  //    2.039  PLANA con 2 o 1 elemento
  //    1.116  vacío    '[]'
  // Y hay casos revueltos (uno trae "/Hogar y textil/Baño/Accesorios de Baño/"
  // DESPUES de "/Hogar y textil/"), asi que la POSICION no sirve.
  //
  // REGLA: la categoría raíz es el PRIMER segmento de la ruta mas larga. No hace
  // falta acertar cuantas jerarquias trae cada uno: la hoja siempre empieza por
  // la raíz ("/Almacén/Desayuno/Mermeladas/" -> "Almacén").
  //
  // Se probaron dos reglas antes y las dos dieron mal:
  //   - `arr[arr.length-1]` (lo que hace el servidor): en la forma ANIDADA eso
  //     es una LISTA, no un string -> 6.018 opciones con el texto pegado.
  //     (En la base, el servidor solo tiene la forma plana y por eso alla anda.)
  //   - "el string mas corto": con "/Hogar y textil/Baño/Accesorios de Baño/"
  //     elegia "Accesorios de Baño" como si fuera raíz.
  function raizDeCats(cats) {
    if (!cats || cats === '[]') return '';
    var arr;
    try {
      arr = typeof cats === 'string' ? JSON.parse(cats) : cats;
    } catch (e) {
      return '';
    }
    if (!arr || !arr.length) return '';
    var larga = '';
    (function recorrer(x) {
      if (!x) return;
      if (typeof x === 'string') {
        if (x.length > larga.length) larga = x;
        return;
      }
      if (Object.prototype.toString.call(x) === '[object Array]') {
        for (var i = 0; i < x.length; i++) recorrer(x[i]);
      }
    })(arr);
    // '/Almacén/Desayuno/Mermeladas/' -> 'Almacén'
    return larga.replace(/^\/+/, '').split('/')[0] || '';
  }

  // ---- carrito y "mejor súper para esta lista" (sección 59) ----
  //
  // Espejo de `calcularAhorro` + `detalleProducto` + `porSuper` de
  // app/server.js. Se mantiene la MISMA forma de respuesta para que la página
  // no tenga dos códigos: si cambia uno, cambia el otro.
  function calcularCarrito(cuerpo) {
    var items = (cuerpo && cuerpo.items) || [];
    var pedidos = (cuerpo && cuerpo.supers) || [];
    var detalle = [];
    var total = 0, ahorro = 0, ahorroDto = 0, referencia = 0, totalOptimo = 0;

    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var ean = String(it.ean);
      var cant = Math.max(1, parseInt(it.cantidad, 10) || 1);
      var precios = DATOS.precios[ean] || {};
      var opciones = [];
      var todas = [];       // sin filtrar por supers tildados (para la bolsa)
      for (var sid in precios) {
        var v = precios[sid];
        if (!v || v.available !== 1 || !(v.price > 0)) continue;
        var op = { sid: sid, precio: v.price, lista: v.unit_price,
                   texto_dto: v.discount || null };
        todas.push(op);
        if (pedidos.length && pedidos.indexOf(sid) === -1) continue;
        opciones.push(op);
      }
      if (!opciones.length && todas.length && it.super) {
        // La bolsa puede ser de un super que no esta tildado en la pagina.
        var soloBolsa = todas.filter(function (o) { return o.sid === it.super; });
        if (soloBolsa.length) opciones = soloBolsa.slice();
      }
      if (!opciones.length) {
        detalle.push({ ean: ean, cantidad: cant, sin_datos: true, opciones: [],
                       ahorro: 0, ahorro_dto: 0, _cant: cant });
        continue;
      }
      opciones.sort(function (a, b) { return a.precio - b.precio; });
      // Con bolsa: se compra en el super de la bolsa (si lo tiene).
      var enBolsa = it.super
        ? todas.find(function (o) { return o.sid === it.super; }) : null;
      var compra = enBolsa || opciones[0];
      // "Mas caro" es el super mas caro que NO sea donde se compra (mismo
      // criterio que detalleProducto en server.js). Si se compra en la bolsa
      // mas cara, no tiene sentido compararse con si mismo.
      var otros = opciones.filter(function (o) { return o.sid !== compra.sid; });
      var caro = otros.length ? otros[otros.length - 1] : null;
      var ahorroUnit = caro ? Math.max(0, caro.precio - compra.precio) : 0;
      detalle.push({
        ean: ean, cantidad: cant, sin_datos: false,
        unidad_compra: compra.sid, precio_compra: compra.precio,
        unidad_barata: opciones[0].sid, precio_barato: opciones[0].precio,
        unidad_cara: caro ? caro.sid : null,
        precio_caro: caro ? caro.precio : null,
        ahorro: Math.round(ahorroUnit * cant * 100) / 100,
        ahorro_dto: 0,
        dto_texto: compra.texto_dto, dto_pct: 0,
        opciones: opciones,
        _cant: cant,
      });
      total += compra.precio * cant;
      ahorro += ahorroUnit * cant;
      totalOptimo += compra.precio * cant;
      referencia += (caro ? caro.precio : compra.precio) * cant;
    }

    var pct = referencia > 0 ? (ahorro / referencia) * 100 : 0;
    var salida = {
      detalle: detalle,
      subtotal: Math.round(total * 100) / 100,
      total: Math.round(total * 100) / 100,
      total_optimo: Math.round(totalOptimo * 100) / 100,
      ahorro_potencial: 0,
      ahorro: Math.round(ahorro * 100) / 100,
      ahorro_dto: Math.round(ahorroDto * 100) / 100,
      ahorro_pct: Math.round(pct * 10) / 10,
      referencia: Math.round(referencia * 100) / 100,
      sin_datos: detalle.filter(function (d) { return d.sin_datos; }).length,
    };
    salida.super_de_la_lista = porSuperLocal(detalle);
    // `_cant` es sólo para el cálculo: no viaja a la página.
    salida.detalle = detalle.map(function (d) {
      var c = {}; for (var k in d) if (k !== '_cant') c[k] = d[k]; return c;
    });
    return salida;
  }

  // "¿En qué súper me conviene comprar esta lista?" — misma regla y mismo orden
  // que `porSuper` en app/server.js (leer el comentario de allá: comparar
  // totales de listas que no cubren lo mismo da resultados falsos).
  function porSuperLocal(detalle) {
    var acum = {}, totalLista = 0, conDatos = 0;
    for (var i = 0; i < detalle.length; i++) {
      var d = detalle[i];
      if (d.sin_datos) continue;
      conDatos++;
      totalLista += d.precio_compra * d._cant;
      for (var j = 0; j < (d.opciones || []).length; j++) {
        var o = d.opciones[j];
        var a = acum[o.sid] = acum[o.sid] || { sid: o.sid, total: 0, n: 0 };
        a.total += o.precio * d._cant;
        a.n += 1;
      }
    }
    var totales = Object.keys(acum).map(function (k) {
      return { sid: acum[k].sid, n: acum[k].n,
               total: Math.round(acum[k].total * 100) / 100,
               cubre: conDatos ? acum[k].n / conDatos : 0,
               faltan: conDatos - acum[k].n };
    }).sort(function (a, b) { return b.n - a.n || a.total - b.total; });

    var reparto = {};
    for (var m = 0; m < detalle.length; m++) {
      var dm = detalle[m];
      if (dm.sin_datos || !dm.opciones.length) continue;
      var mejor = dm.opciones[0];
      var r = reparto[mejor.sid] = reparto[mejor.sid]
        || { sid: mejor.sid, total: 0, n: 0, eans: [] };
      r.total += mejor.precio * dm._cant;
      r.n++;
      r.eans.push(dm.ean);
    }
    var mezcla = Object.keys(reparto).map(function (k) {
      return { sid: k, n: reparto[k].n, eans: reparto[k].eans,
               total: Math.round(reparto[k].total * 100) / 100 };
    }).sort(function (a, b) { return b.total - a.total; });
    var totalMezcla = 0;
    for (var z = 0; z < mezcla.length; z++) totalMezcla += mezcla[z].total;
    totalMezcla = Math.round(totalMezcla * 100) / 100;

    var completo = null;
    for (var q = 0; q < totales.length; q++) {
      if (totales[q].n === conDatos) { completo = totales[q]; break; }
    }
    return {
      productos: conDatos,
      total_lista: Math.round(totalLista * 100) / 100,
      por_super: totales,
      todo_en_uno: completo ? completo.sid : null,
      reparto: { paradas: mezcla.length, total: totalMezcla, supers: mezcla },
      ahorro_reparto: completo
        ? Math.round((completo.total - totalMezcla) * 100) / 100 : null,
    };
  }

  // Fecha que se muestra arriba como "Actualizado: ...".
  //
  // OJO: `DATOS.fecha_datos` sale de `MAX(date) FROM price_history`, y Bm, una
  // sola fila con fecha de hoy lo corre un dia. Medido el 13/12: la unica fila
  // del 11 era un precio centinela (999999) de VEA; el resto de los supers era
  // del 10. El encabezado decia "Actualizado: 2026-12-13" mientras cada chip
  // decia "3 d": dos fechas distintas en la misma pantalla.
  //
  // Se usa la foto REAL: la fecha en la que CADA super tiene sus precios. La
  // del encabezado es la mas reciente de las cinco, y los supers que quedaron
  // atras ya los marca su chip (`al_dia` es false). Sin `actualizacion` (un
  // paquete viejo) se cae a `fecha_datos`, que es lo unico que hay.
  function fechaDeDatos() {
    var a = DATOS.actualizacion;
    if (!a) return DATOS.fecha_datos || null;
    var mejor = null;
    for (var sid in a) {
      var f = a[sid] && a[sid].fecha;
      if (f && (!mejor || f > mejor)) mejor = f;
    }
    return mejor || DATOS.fecha_datos || null;
  }

  // Historial de un producto con la MISMA forma que el servidor:
  // `[{date, prices: {super: {price, available}}}]` ordenado por fecha.
  //
  // `datos.json` lo guarda al reves (fecha -> super -> precio) porque asi pesa
  // menos: esa conversion se hace aca, una vez por pedido (la pagina pide uno
  // solo al abrir el grafico).
  function historialDe(ean) {
    var h = DATOS.historial && DATOS.historial[ean];
    if (!h) return [];
    var fechas = Object.keys(h).sort();
    var salida = [];
    for (var i = 0; i < fechas.length; i++) {
      var precios = {};
      var delDia = h[fechas[i]] || {};
      for (var sid in delDia) {
        var v = delDia[sid];
        // En el paquete el precio viene pelado; se acepta tambien el formato
        // completo por si algun dia cambia.
        if (v && typeof v === 'object') {
          precios[sid] = { price: v.price, available: v.available == null ? 1 : v.available };
        } else if (v != null) {
          precios[sid] = { price: v, available: 1 };
        }
      }
      salida.push({ date: fechas[i], prices: precios });
    }
    return salida;
  }

  // Diferencia del producto, en fraccion (0.25 = 25% mas caro en el peor super).
  // Es exactamente lo que calcula el servidor: `1 - (menor / mayor)`, y 0
  // cuando no hay nada que comparar.
  function difDe(p) {
    if (!p || !(p.mayor > 0) || !(p.mayor > p.menor)) return 0;
    return 1 - p.menor / p.mayor;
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
    // OJO CON `location.origin` EN file://
    // En un HTML abierto como archivo, `location.origin` es la CADENA "null"
    // (no un objeto URL válido). `new URL('/api/x', 'null')` explota con
    // "URL constructor: null is not a valid URL". Chrome lo perdona y
    // Firefox NO: el MarketMax.html abría en blanco en Firefox.
    // Se usa una base fija: lo único que se lee es el path y el query.
    var base = (/^https?:$/.test(location.protocol)) ? location.origin
                                                     : 'http://localhost';
    var u = new URL(url, base);
    var ruta = u.pathname;
    var params = u.searchParams;

    if (ruta === '/api/products') return json(productos(params));

    if (ruta === '/api/stats') {
      var conPrecio = DATOS.productos.length;
      var comparables = DATOS.productos.filter(function (p) { return p.n_supers >= 2; }).length;
      return json({
        total: conPrecio, comparables: comparables,
        updated_at: fechaDeDatos(),
        stores: listaSupers(),
        modo: 'local',
      });
    }

    if (ruta === '/api/stores') return json(listaSupers());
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
      // Misma regla que el servidor (app/server.js, /api/categories): de cada
      // producto se toma su categoria RAIZ y se cuenta cuantos productos tiene.
      //
      // ANTES aca se hacia `String(p.cats).split(/[,;]/)`, o sea que se partia
      // el texto JSON de `cats` por comas y quedaban pedazos como
      // `"/Aire Libre y Ocio/"]]` (con comillas y corchetes) como si fueran
      // categorias. Resultado: 3.937 opciones en el desplegable en vez de 22,
      // los nombres rotos, y el filtro sin poder encontrar nada porque el value
      // de cada opcion no coincidia con ninguna categoria real.
      var cats = {};
      DATOS.productos.forEach(function (p) {
        var raiz = raizDeCats(p.cats);
        if (raiz) cats[raiz] = (cats[raiz] || 0) + 1;
      });
      // Mismo formato y ORDEN que el servidor: cantidades de mayor a menor.
      return json(Object.keys(cats)
        .map(function (c) { return [c, cats[c]]; })
        .sort(function (a, b) { return b[1] - a[1]; }));
    }

    if (ruta === '/api/health') {
      // El semaforo de arriba. Se cuenta con los datos del paquete, y los
      // locales propios entran con sus propios precios manuales.
      var h = {};
      var cfgH = config();
      var cuenta = {};
      (DATOS.productos || []).forEach(function (p) {
        var pr = DATOS.precios[p.ean] || {};
        for (var sid in pr) {
          if (pr[sid] && pr[sid].available === 1 && pr[sid].price > 0) {
            cuenta[sid] = (cuenta[sid] || 0) + 1;
          }
        }
      });
      // Los manuales de esta PC cuentan salvo que "rankings" este apagado.
      if (cfgH.en_rankings && !cfgH.ocultos) {
        manualesLista().forEach(function (mi) {
          cuenta[mi.store_id] = (cuenta[mi.store_id] || 0) + 1;
        });
      }
      listaSupers().forEach(function (s) {
        var n = cuenta[s.id] || 0;
        h[s.id] = {
          nombre: s.nombre,
          status: s.es_local ? (n > 0 ? 'ok' : 'warning')
                             : (n > 1000 ? 'ok' : (n > 0 ? 'warning' : 'error')),
          total: n, modo: 'local',
        };
      });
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
      // Si viene `list_name` en la query, se borra SOLO si el producto esta
      // en esa lista (mismo criterio que el servidor). Antes se borraba
      // siempre: mover un producto a otra lista con POST + DELETE lo
      // terminaba BORRANDO de todo (la seccion 65 lo movio y desaparecio).
      var listaPedida = params.get('list_name');
      if (!listaPedida || (g[ean] || 'Favoritos') === listaPedida) {
        delete g[ean];
        guardarFavs(g);
      }
      return json({ success: true, local: true });
    }
    // --- renombrar una lista (seccion 75) ---
    // Mismo criterio que el servidor: Favoritos no se renombra; si el nombre
    // nuevo ya existe, los productos caen ahi (es un merge). El nombre de una
    // lista VACIA vive solo en localStorage (`marketmax_listas_vacias`): aca
    // se cambia tambien.
    if (ruta === '/api/watchlist/renombrar' && metodo === 'POST') {
      var viejo = String(cuerpo.viejo || '').trim();
      var nuevo = String(cuerpo.nuevo || '').trim();
      if (!viejo || !nuevo) return json({ error: 'Falta el nombre' }, 400);
      if (viejo === 'Favoritos' || nuevo === 'Favoritos')
        return json({ error: 'La lista Favoritos no se puede renombrar' }, 400);
      var favs2 = favs();
      var movidos = 0;
      for (var ean2 in favs2) {
        if ((favs2[ean2] || 'Favoritos') === viejo) { favs2[ean2] = nuevo; movidos++; }
      }
      guardarFavs(favs2);
      try {
        var vacias = JSON.parse(localStorage.getItem('marketmax_listas_vacias') || '[]');
        vacias = vacias.map(function (n) { return n === viejo ? nuevo : n; });
        // sin duplicados
        vacias = vacias.filter(function (n, i) { return vacias.indexOf(n) === i; });
        localStorage.setItem('marketmax_listas_vacias', JSON.stringify(vacias));
      } catch (e) { /* no bloquea */ }
      return json({ success: true, movidos: movidos, local: true });
    }
    // --- eliminar una lista (seccion 78) ---
    // Saca los productos de esa lista del localStorage y el nombre de las
    // listas vacias. Favoritos no se borra (mismo criterio que el servidor).
    if (ruta === '/api/watchlist/eliminar' && metodo === 'POST') {
      var nombreLista = String(cuerpo.lista || '').trim();
      if (!nombreLista) return json({ error: 'Falta el nombre de la lista' }, 400);
      if (nombreLista === 'Favoritos')
        return json({ error: 'La lista Favoritos no se puede eliminar' }, 400);
      var favs3 = favs();
      var borrados = 0;
      for (var ean3 in favs3) {
        if ((favs3[ean3] || 'Favoritos') === nombreLista) {
          delete favs3[ean3];
          borrados++;
        }
      }
      guardarFavs(favs3);
      try {
        var vacias2 = JSON.parse(localStorage.getItem('marketmax_listas_vacias') || '[]');
        vacias2 = vacias2.filter(function (n) { return n !== nombreLista; });
        localStorage.setItem('marketmax_listas_vacias', JSON.stringify(vacias2));
      } catch (e) { /* no bloquea */ }
      return json({ success: true, borrados: borrados, local: true });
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

    // --- subir las alertas al Worker (seccion 71) ---
    // El paquete NO tiene servidor: las alertas que marca mama viven en
    // localStorage. Para que la corrida diaria de Actions las avise por
    // Telegram, se mandan al Worker de Cloudflare, que las deja en el repo.
    if (ruta === '/api/alertas/publicar' && metodo === 'POST') {
      return publicarAlertas();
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
    // OJO CON LA BARRA: la pagina pide `/api/history/<ean>` (ver
    // `fetch(`/api/history/${ean}`)` en index.html). Esta rama manejaba solo
    // `/api/history?ean=...`, asi que en la PC de mama los graficos salian
    // SIEMPRE vacios: la ruta no matcheaba y el .exe contestaba 404.
    // Se aceptan las dos formas.
    //
    // OJO CON LA FORMA: el servidor devuelve un ARRAY de
    // `{date, prices: {super: {price, available}}}`, ordenado por fecha. Aca se
    // devolvia el objeto `{fecha: {super: precio}}` tal cual viene en
    // `datos.json`, y la pagina hace `[...currentHistoryData]`: con un objeto
    // tira "currentHistoryData is not iterable" y el grafico queda en blanco
    // aunque la ruta conteste 200. La forma tiene que ser la del servidor.
    if (ruta === '/api/history' || ruta.indexOf('/api/history/') === 0) {
      var e3 = ruta === '/api/history'
        ? params.get('ean')
        : decodeURIComponent(ruta.slice('/api/history/'.length));
      return json(historialDe(e3));
    }

    // --- links a la ficha de cada super (boton "Ver mas") ---
    // Tambien faltaba: la pagina pide `/api/product_links/<ean>` para el boton
    // que abre el producto en el super. El paquete YA trae el link de cada
    // precio, asi que se arma desde ahi.
    if (ruta.indexOf('/api/product_links/') === 0) {
      var e5 = decodeURIComponent(ruta.slice('/api/product_links/'.length));
      var pp = DATOS.precios[e5] || {};
      var salidaLinks = {};
      for (var sid5 in pp) {
        salidaLinks[sid5] = {
          link: pp[sid5].link || null,
          price: pp[sid5].price == null ? null : pp[sid5].price,
          available: pp[sid5].available,
        };
      }
      return json(salidaLinks);
    }

    // --- carrito: calcular en la propia página (sección 59) ---
    //
    // ANTES esto contestaba 503 "necesita el servidor", así que en la PC de mamá
    // el carrito y el "mejor súper para la lista" no existían. Los precios del
    // paquete alcanzan para calcularlo igual: es el mismo dato que usa la tabla.
    if (ruta === '/api/cart/calcular') {
      return json(calcularCarrito(cuerpo));
    }

    // --- CARRITO GUARDADO: historial de compras y bandeja (en esta PC) ---
    // Antes estas rutas no existian: el interceptor las dejaba pasar a la red
    // y en file:// fetch tiraba "Failed to fetch" (el error que reporto Juan
    // al tocar "Guardar compra"). Aca se responden desde localStorage.
    //
    // Hay DOS cosas distintas, como pidio Juan:
    //   historial: compras ya confirmadas (las del viejo /api/cart), editables
    //   bandeja:   la "entrada" de productos comprados que todavia hay que
    //              clasificar (asignarle super / lista). Sale de vaciar el
    //              carrito o de agregar a mano.
    if (ruta === '/api/cart/summary') {
      var compras = comprasGuardadas();
      var desde = (params.get('desde') || '1970-01-01').slice(0, 10);
      var hasta = (params.get('hasta') || '9999-12-31').slice(0, 10);
      var porDia = {};
      compras.forEach(function (c) {
        if (c.fecha < desde || c.fecha > hasta) return;
        var d = porDia[c.fecha] = porDia[c.fecha] || { fecha: c.fecha, ahorro: 0, total: 0, compras: 0 };
        d.ahorro += c.ahorro || 0;
        d.total += c.total || 0;
        d.compras += 1;
      });
      var serie = Object.keys(porDia).sort().map(function (k) { return porDia[k]; });
      return json({
        serie: serie,
        ahorro_total: Math.round(serie.reduce(function (a, f) { return a + (f.ahorro || 0); }, 0) * 100) / 100,
      });
    }
    if (ruta === '/api/cart' || ruta.indexOf('/api/cart/') === 0) {
      var idCart = ruta.indexOf('/api/cart/') === 0
        ? decodeURIComponent(ruta.slice('/api/cart/'.length)) : null;
      if (!idCart && metodo === 'GET') return json(comprasGuardadas());
      if (!idCart && metodo === 'POST') return guardarCompraLocal(cuerpo);
      if (idCart && metodo === 'PUT') return editarCompraLocal(idCart, cuerpo);
      if (idCart && metodo === 'DELETE') return borrarCompraLocal(idCart);
    }
    // Bandeja: productos que salieron del carrito y esperan clasificacion.
    if (ruta === '/api/bandeja' && metodo === 'GET') return json(bandeja());
    if (ruta === '/api/bandeja' && metodo === 'POST') {
      var b = bandeja();
      var items = (cuerpo && cuerpo.items) || [];
      for (var ib = 0; ib < items.length; ib++) {
        var itb = items[ib];
        if (!itb || !itb.ean) continue;
        var ya = b.find(function (x) { return x.ean === String(itb.ean); });
        var fila = {
          ean: String(itb.ean), nombre: itb.nombre || (ya && ya.nombre) || '',
          cantidad: itb.cantidad || (ya && ya.cantidad) || 1,
          precio: itb.precio != null ? itb.precio : (ya && ya.precio),
          super: itb.super !== undefined ? itb.super : (ya && ya.super) || null,
          lista: itb.lista !== undefined ? itb.lista : (ya && ya.lista) || null,
          compra: itb.compra || (ya && ya.compra) || null,
          fecha: itb.fecha || (ya && ya.fecha) || null,
        };
        if (ya) { Object.assign(ya, fila); }
        else b.unshift(fila);
      }
      guardarBandeja(b);
      return json({ success: true, bandeja: b, local: true });
    }
    if (ruta === '/api/bandeja' && metodo === 'PUT') {
      // Editar una fila: asignarle super/lista o cambiarlo.
      var b2 = bandeja();
      var cambio = (cuerpo && cuerpo.items) || [];
      cambio.forEach(function (c) {
        var x = b2.find(function (y) { return y.ean === String(c.ean); });
        if (!x) return;
        if (c.super !== undefined) x.super = c.super;
        if (c.lista !== undefined) x.lista = c.lista;
        if (c.cantidad !== undefined) x.cantidad = c.cantidad;
        if (c.nombre !== undefined) x.nombre = c.nombre;
      });
      guardarBandeja(b2);
      return json({ success: true, bandeja: b2, local: true });
    }
    if (ruta === '/api/bandeja' && metodo === 'DELETE') {
      var b3 = bandeja();
      if (cuerpo && cuerpo.ean) {
        b3 = b3.filter(function (x) { return String(x.ean) !== String(cuerpo.ean); });
      } else if (cuerpo && cuerpo.vaciar) {
        b3 = [];
      }
      guardarBandeja(b3);
      return json({ success: true, bandeja: b3, local: true });
    }
    // --- sesión: en modo local NO se inicia sesión contra nadie ---
    //
    // OJO CON EL 200 (sección 56): antes esto contestaba
    //   {error: '...', local: true} con status 200
    // La página (submitAuth) mira `res.ok` y, si es true, sigue como si hubiera
    // entrado bien:
    //   guardarSesion(TOKEN_KEY, data.token)      // undefined
    //   guardarSesion(USER_KEY,  data.username)   // undefined
    // localStorage guarda el STRING "undefined", que es truthy, así que
    // currentUser() devolvía "undefined" y el botón quedaba en
    // "👤 undefined · Salir". Medido: await fetch(...).json() -> sin token ni
    // username, y localStorage.marketmax_user === 'undefined'.
    //
    // Ahora se contesta 200 SOLO si de verdad hay un usuario con el que entrar,
    // y si no hay (modo local): 409, que la página trata como error y muestra
    // el mensaje. Un "no hace falta entrar" NO es un login exitoso.
    if (ruta === '/api/login' || ruta === '/api/acceso') {
      // El usuario que se ESCRIBIÓ manda (sección 62).
      //
      // ANTES se devolvía siempre `PERFIL`, que se elige por "el perfil con más
      // listas": raderlycampos tiene 13 y juanserra 0, así que entrar como
      // juanserra mostraba "raderlycampos · Salir". El login del paquete ignora
      // la clave (no hay a quién pedírsela) pero el NOMBRE sí hay que respetarlo.
      //
      // Si el usuario escrito no está en los perfiles del paquete, se contesta
      // 409 con lo que sí hay, en vez de entrar como otro sin avisar.
      var pedido = String((cuerpo && cuerpo.username) || '').trim().toLowerCase();
      var perfiles = (DATOS && DATOS.perfiles) || {};
      var elegido = null;
      if (pedido) {
        for (var nombre in perfiles) {
          if (String(nombre).toLowerCase() === pedido) { elegido = nombre; break; }
        }
      }
      if (elegido) {
        PERFIL = elegido;
        try { localStorage.setItem(K_PERFIL, elegido); } catch (e) {}
        return json({
          token: 'local',
          username: elegido,
          recordar: true,
          local: true,
          mensaje: 'Entraste como ' + elegido + ' (datos del paquete).',
        });
      }
      if (typeof PERFIL === 'string' && PERFIL) {
        // Escribió un usuario que NO está en el paquete: no se lo mete como
        // si nada (antes quedaba entrando como raderlycampos sin decir nada).
        if (pedido) {
          var hay = Object.keys(perfiles).join(', ') || '(ninguno)';
          return json({
            error: 'El usuario "' + pedido + '" no viene en este paquete. ' +
                   'Los que están: ' + hay + '.',
            local: true,
          }, 409);
        }
        return json({
          token: 'local',
          username: PERFIL,
          recordar: true,
          local: true,
          mensaje: 'En esta PC no hace falta ingresar: se usa el perfil ' +
                   PERFIL + ', que ya viene en el paquete.',
        });
      }
      return json({
        error: 'En esta PC no hace falta ingresar, pero el paquete no trae ' +
               'ningún perfil para usar. Pedile un paquete nuevo a quien te ' +
               'lo mandó.',
        local: true,
      }, 409);
    }
    if (ruta === '/api/logout') {
      // Sin servidor no hay sesión que cerrar, pero la página tiene que poder
      // salir sin romperse.
      return json({ ok: true, local: true });
    }
    if (ruta === '/api/register') {
      // Crear una cuenta necesita un servidor donde guardarla. Antes se
      // contestaba 200 y la página guardaba "undefined" como usuario.
      return json({
        error: 'En esta PC no se pueden crear cuentas: el paquete abre con el ' +
               'perfil que ya trae adentro.',
        local: true,
      }, 409);
    }

    // ---------------- GESTIONAR en modo local (seccion 49) ----------------
    // Sin servidor, todo esto se guarda en localStorage. Los LOCALES propios y
    // los PRODUCTOS manuales son de esta PC: no viajan en el paquete y no se
    // pisan cuando baja uno nuevo (se fusionan, como los favoritos).
    var mm = ruta.match(/^\/api\/manual_product(?:\/([^/]+))?$/);
    if (mm) {
      var eanRuta = mm[1] ? decodeURIComponent(mm[1]) : null;
      if (!eanRuta && metodo === 'GET') return json({ productos: manualesVista() });
      if (!eanRuta && metodo === 'POST') return altaManual(cuerpo);
      if (!eanRuta && metodo === 'DELETE') return borrarTodosManuales();
      if (eanRuta && metodo === 'PUT') return editarManual(eanRuta, cuerpo);
      if (eanRuta && metodo === 'DELETE') return borrarManual(eanRuta);
    }

    // Precios que el catalogo ya trae para un producto (para el selector
    // "usá un precio que ya trae el catálogo" de la pestaña Agregar).
    if (ruta.indexOf('/api/manual_product/precios/') === 0) {
      var ep = decodeURIComponent(ruta.slice('/api/manual_product/precios/'.length));
      var pr = DATOS.precios[ep] || {};
      var listaPrecios = [];
      for (var sid6 in pr) {
        // Los locales propios no vienen en el paquete: no hace falta filtrarlos.
        if (pr[sid6].available === 1 && pr[sid6].price > 0) {
          listaPrecios.push({ supermarket: sid6, nombre: nombreDe(sid6),
                              price: pr[sid6].price });
        }
      }
      listaPrecios.sort(function (a, b) { return a.price - b.price; });
      return json({ precios: listaPrecios });
    }

    if (ruta === '/api/location' && metodo === 'GET') return json({ locales: locales() });
    if (ruta === '/api/location' && metodo === 'POST') return altaLocal(cuerpo);
    if (ruta.indexOf('/api/location/') === 0) {
      var idLoc = decodeURIComponent(ruta.split('/').pop());
      if (metodo === 'PUT') return editarLocal(idLoc, cuerpo);
      if (metodo === 'DELETE') return borrarLocal(idLoc);
    }

    if (ruta === '/api/manual_config') {
      if (metodo === 'GET') return json(config());
      if (metodo === 'PUT') {
        var c = config();
        if (cuerpo.en_rankings !== undefined) c.en_rankings = !!cuerpo.en_rankings;
        if (cuerpo.en_comparaciones !== undefined) c.en_comparaciones = !!cuerpo.en_comparaciones;
        if (cuerpo.ocultos !== undefined) c.ocultos = !!cuerpo.ocultos;
        localStorage.setItem(K_CONFIG, JSON.stringify(c));
        return json(Object.assign({ success: true }, c));
      }
    }

    if (ruta === '/api/report' || ruta === '/api/save_purchase') {
      return noDisponible('Guardar en la base');
    }

    // --- Prueba de Telegram (seccion 68; 73: ahora por el Worker) ---
    // ANTES se le pedia el pong al servidor de Juan por la URL del tunel de la
    // PC (`telegram_ping_url`), que esta apagada -> "no llego" siempre. Ahora
    // se lo pide al Worker (siempre arriba): manda el mensaje al chat privado
    // del perfil. Necesita `alertas_worker_url` + codigo del perfil.
    if (ruta === '/api/telegram/ping') {
      var workerUrl = DATOS && DATOS.alertas_worker_url;
      if (!workerUrl) {
        return json({ ok: false,
          error: 'Este paquete no trae la URL del Worker para probar Telegram.' }, 503);
      }
      var codigoPing = codigoAcceso();
      if (!codigoPing) {
        return json({ ok: false,
          error: 'Este paquete no trae tu codigo de acceso para probar Telegram.' }, 400);
      }
      // El endpoint /probar esta en la MISMA base del Worker (/alertas ->
      // /probar).
      var probarUrl = workerUrl.replace(/\/alertas\/?$/, '') + '/probar';
      return fetchOriginal(probarUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ codigo: codigoPing }),
      })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          return json({ ok: !!(d && d.ok), pong: !!(d && d.pong),
                        error: (d && d.error) || null });
        })
        .catch(function (e) {
          return json({ ok: false, error: 'No se pudo llegar al Worker: ' + e.message }, 502);
        });
    }

  // ------------------- subir alertas al Worker (seccion 71) -----------------
  // `datos.json` trae `alertas_worker_url` (la URL del Worker de Cloudflare)
  // y `accesos` (codigo `usuario-secreto` por perfil). Se usa el del PERFIL
  // que se esta viendo, no el primero: cada PC tiene el suyo.
  //
  // La regla de las alertas ya la valida el Worker (sha256 contra el hash
  // del repo). Aca solo se manda por HTTP.
  function codigoAcceso() {
    var m = (DATOS && DATOS.accesos) || {};
    if (PERFIL && m[PERFIL]) return m[PERFIL];
    // Si el perfil no trae codigo, probar con el unico que haya: es el caso
    // de un paquete de una sola persona (mama).
    var claves = Object.keys(m);
    return claves.length === 1 ? m[claves[0]] : null;
  }

  function publicarAlertas() {
    var url = DATOS && DATOS.alertas_worker_url;
    if (!url) {
      return json({ ok: false,
        error: 'Este paquete no trae la URL para subir alertas.' }, 503);
    }
    var codigo = codigoAcceso();
    if (!codigo) {
      return json({ ok: false,
        error: 'Este paquete no trae tu codigo de acceso. Pedile a quien te ' +
               'lo pasa que lo arme de nuevo con tu codigo.' }, 400);
    }
    var lista = alertas();
    // Se manda con fetchOriginal: la URL del Worker no es /api/ del nuestro,
    // pero el interceptor intercepta TODO lo que tenga `?acceso=`, mejor no
    // dar vueltas por el.
    return fetchOriginal(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ codigo: codigo, alertas: lista }),
    }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok || !d || !d.ok) {
          return json({ ok: false,
            error: (d && d.error) || ('El Worker respondio ' + r.status) }, r.status);
        }
        return json({ ok: true, usuario: d.usuario, alertas: d.alertas });
      });
    }).catch(function (e) {
      return json({ ok: false,
        error: 'No se pudo subir: ' + (e && e.message ? e.message : e) }, 502);
    });
  }

    return null;   // no la manejamos nosotros: se deja pasar
  }

  // ---------------------------------------- GESTIONAR: helpers
  function leer(clave, porDefecto) {
    try {
      var v = JSON.parse(localStorage.getItem(clave) || 'null');
      return v === null ? porDefecto : v;
    } catch (e) { return porDefecto; }
  }
  function manualesLista() { return leer(K_MANUALES, []); }
  function guardarManuales(a) { localStorage.setItem(K_MANUALES, JSON.stringify(a)); }
  function locales() { return leer(K_LOCALES, []); }
  function guardarLocales(a) { localStorage.setItem(K_LOCALES, JSON.stringify(a)); }

  // ---------------------------------------- CARRITO GUARDADO (local)
  // Historial de compras confirmadas. Misma forma que devuelve el servidor en
  // GET /api/cart: una lista de compras, cada una con sus `items`.
  function comprasGuardadas() { return leer(K_COMPRAS, []); }
  function guardarCompras(a) { localStorage.setItem(K_COMPRAS, JSON.stringify(a)); }

  function guardarCompraLocal(cuerpo) {
    var items = (cuerpo && cuerpo.items) || [];
    if (!items.length) return json({ error: 'El carrito esta vacio' }, 400);
    var storeId = String((cuerpo && cuerpo.store_id) || '');
    var existe = storeId && (esLocal(storeId) || (DATOS.supers || []).some(function (s) { return s.id === storeId; }));
    // El super es OPCIONAL: en la bandeja se puede asignar despues. Antes
    // `guardarCompra` preguntaba con un prompt; ahora puede venir vacio.
    if (storeId && !existe) return json({ error: 'Supermercado desconocido' }, 400);
    var dia = String((cuerpo && cuerpo.fecha) || new Date().toISOString()).slice(0, 10);
    var calc = calcularCarrito({ items: items, supers: cuerpo && cuerpo.supers });
    var total = 0;
    items.forEach(function (it) {
      total += (Number(it.precio) || 0) * (Number(it.cantidad) || 1);
    });
    var compra = {
      id: 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
      store_id: storeId || null,
      fecha: dia,
      total: Math.round(total * 100) / 100,
      ahorro: calc.ahorro || 0,
      creado_en: new Date().toISOString(),
      items: items.map(function (it) {
        return {
          ean: String(it.ean), nombre: it.nombre || null,
          cantidad: Number(it.cantidad) || 1, precio: it.precio == null ? null : it.precio,
          precio_alterno: it.precio_alterno == null ? null : it.precio_alterno,
          verificado: it.verificado || null, motivo: it.motivo || null,
        };
      }),
    };
    var lista = comprasGuardadas();
    lista.unshift(compra);
    guardarCompras(lista);
    return json({
      success: true, id: compra.id, ahorro: compra.ahorro,
      ahorro_pct: calc.ahorro_pct || 0, total: compra.total,
      totals: calc.totals || {}, local: true,
    });
  }

  function editarCompraLocal(id, cuerpo) {
    // Editar una compra del historial (seccion 66): fecha, super e items.
    var lista = comprasGuardadas();
    var i = lista.findIndex(function (c) { return String(c.id) === String(id); });
    if (i < 0) return json({ error: 'Compra no encontrada' }, 404);
    var c = lista[i];
    if (cuerpo && cuerpo.fecha) c.fecha = String(cuerpo.fecha).slice(0, 10);
    if (cuerpo && cuerpo.store_id !== undefined) c.store_id = cuerpo.store_id || null;
    if (cuerpo && Array.isArray(cuerpo.items)) {
      var total = 0;
      c.items = cuerpo.items.map(function (it) {
        total += (Number(it.precio) || 0) * (Number(it.cantidad) || 1);
        return {
          ean: String(it.ean), nombre: it.nombre || null,
          cantidad: Number(it.cantidad) || 1,
          precio: it.precio == null ? null : Number(it.precio),
          precio_alterno: it.precio_alterno == null ? null : it.precio_alterno,
          verificado: it.verificado || null, motivo: it.motivo || null,
        };
      });
      c.total = Math.round(total * 100) / 100;
    }
    guardarCompras(lista);
    return json({ success: true, local: true });
  }

  function borrarCompraLocal(id) {
    var queda = comprasGuardadas().filter(function (c) { return String(c.id) !== String(id); });
    guardarCompras(queda);
    return json({ success: true, local: true });
  }

  function bandeja() { return leer(K_BANDEJA, []); }
  function guardarBandeja(a) { localStorage.setItem(K_BANDEJA, JSON.stringify(a)); }
  function config() {
    return leer(K_CONFIG, { en_rankings: true, en_comparaciones: true, ocultos: false });
  }

  function nombreDe(id) {
    var l = locales().find(function (x) { return x.id === id; });
    if (l) return l.nombre;
    var s = (DATOS.supers || []).find(function (x) { return x.id === id; });
    return s ? s.nombre : String(id).toUpperCase();
  }
  function esLocal(id) { return locales().some(function (x) { return x.id === id; }); }

  // Los 5 supers del paquete + los locales propios de esta PC. Es lo que arma
  // las columnas de la comparacion y las opciones del selector.
  function listaSupers() {
    var cinco = (DATOS.supers || []).map(function (s) {
      return { id: s.id, nombre: s.nombre, color: s.color, orden: s.orden, es_local: false };
    });
    var propios = locales().map(function (l, i) {
      return { id: l.id, nombre: l.nombre, color: l.color, orden: 1000 + i, es_local: true };
    });
    return cinco.concat(propios);
  }

  // Igual que el servidor: el precio solo acepta numeros.
  function leerPrecio(bruto) {
    var t = String(bruto == null ? '' : bruto).trim().replace(',', '.');
    if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
    var n = Number(t);
    return (isFinite(n) && n > 0 && n <= 100000000) ? n : null;
  }

  function manualesVista() {
    return manualesLista().map(function (x) {
      var delCat = !!x.producto_ean;
      var p = DATOS.productos.find(function (y) { return y.ean === x.ean; }) || {};
      return {
        ean: x.ean,
        name: delCat ? (p.name || x.nombre) : (x.nombre || '(sin nombre)'),
        brand: delCat ? (p.brand || '') : (x.marca || ''),
        supermarket: x.store_id,
        supermarket_nombre: nombreDe(x.store_id),
        es_local: esLocal(x.store_id),
        del_catalogo: delCat,
        price: x.price,
        available: true,
        created_at: x.creado || null,
        updated_at: x.creado || null,
        fecha: x.fecha || null,
        ean_propio: !String(x.ean).startsWith('manual_'),
      };
    });
  }

  function altaManual(cuerpo) {
    var precio = leerPrecio(cuerpo.price);
    if (precio === null) {
      return json({ error: 'El precio tiene que ser un número (ej: 1500 o 1500.50)' }, 400);
    }
    var destino = String(cuerpo.supermarket || '');
    if (!destino || !(esLocal(destino) || (DATOS.supers || []).some(function (s) { return s.id === destino; }))) {
      return json({ error: 'Elegí un supermercado o un local válido' }, 400);
    }
    var lista = manualesLista();
    var prodcat = String(cuerpo.producto_ean || '').trim() || null;
    var ean;
    if (prodcat) {
      // Producto del catalogo: es un precio MAS de ese producto. Como en el
      // servidor, solo sobre un LOCAL propio: el precio del super lo trae el
      // paquete y pisarlo mentiria hasta la proxima actualizacion.
      if (!esLocal(destino)) {
        return json({ error: 'Para un producto del catálogo, elegí uno de tus locales. ' +
                             'El precio del super lo trae la actualización diaria.' }, 400);
      }
      ean = prodcat;
    }
    if (!ean) {
      var nombre = String(cuerpo.name || '').trim();
      if (!nombre) return json({ error: 'Falta el nombre del producto' }, 400);
      ean = 'manual_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    }
    var ya = lista.some(function (x) { return x.ean === ean && x.store_id === destino; });
    if (ya) {
      return json({ error: 'Ya cargaste ese producto para ese super o local. ' +
                           'Editá el precio desde la pestaña Editar.' }, 409);
    }
    lista.push({
      ean: ean, store_id: destino, producto_ean: prodcat, price: precio,
      nombre: String(cuerpo.name || '').trim(),
      marca: String(cuerpo.brand || '').trim(),
      // Fecha del precio (opcional). Es la que usa el gráfico "Ver más".
      fecha: String(cuerpo.fecha || '').slice(0, 10) || null,
      creado: new Date().toISOString(),
    });
    guardarManuales(lista);
    return json({ success: true, ean: ean, local: true });
  }

  function editarManual(ean, cuerpo) {
    var lista = manualesLista();
    var i = lista.findIndex(function (x) { return x.ean === ean; });
    if (i < 0) return json({ error: 'No es un producto manual tuyo' }, 404);
    var precio = leerPrecio(cuerpo.price);
    if (precio === null) {
      return json({ error: 'El precio tiene que ser un número (ej: 1500 o 1500.50)' }, 400);
    }
    var destino = String(cuerpo.supermarket || '');
    if (!destino || !(esLocal(destino) || (DATOS.supers || []).some(function (s) { return s.id === destino; }))) {
      return json({ error: 'Elegí un supermercado o un local válido' }, 400);
    }
    // Si pasa de un local a un super de los 5 y es del catalogo, no se puede.
    if (lista[i].producto_ean && !esLocal(destino)) {
      return json({ error: 'Ese precio es de un producto del catálogo: tiene que ' +
                           'quedar en un local propio.' }, 400);
    }
    lista[i].price = precio;
    lista[i].store_id = destino;
    if (!lista[i].producto_ean) {
      lista[i].nombre = String(cuerpo.name || lista[i].nombre).trim();
      lista[i].marca = String(cuerpo.brand || lista[i].marca || '').trim();
    }
    guardarManuales(lista);
    return json({ success: true, ean: ean, local: true });
  }

  function borrarManual(ean) {
    var lista = manualesLista();
    var antes = lista.length;
    var queda = lista.filter(function (x) { return x.ean !== ean; });
    guardarManuales(queda);
    return json({ success: true, borrados: antes - queda.length, local: true });
  }

  function borrarTodosManuales() {
    var n = manualesLista().length;
    guardarManuales([]);
    return json({ success: true, borrados: n, local: true });
  }

  function altaLocal(cuerpo) {
    var nombre = String(cuerpo.nombre || '').trim();
    if (!nombre) return json({ error: 'Falta el nombre del local' }, 400);
    if (nombre.length > 60) return json({ error: 'El nombre es demasiado largo' }, 400);
    var ls = locales();
    if (ls.some(function (l) { return l.nombre.toLowerCase() === nombre.toLowerCase(); })) {
      return json({ error: 'Ya tenés un local con ese nombre' }, 409);
    }
    var paleta = ['#8e44ad', '#16a085', '#d35400', '#2c3e50', '#c0392b',
                  '#27ae60', '#2980b9', '#7f8c8d'];
    var color = /^#[0-9a-fA-F]{6}$/.test(String(cuerpo.color || ''))
      ? cuerpo.color : paleta[ls.length % paleta.length];
    var id = 'loc_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    var nuevo = { id: id, nombre: nombre, color: color, en_compra: true };
    ls.push(nuevo);
    guardarLocales(ls);
    return json({ success: true, id: id, nombre: nombre, color: color,
                  en_compra: true, local: true });
  }

  function editarLocal(id, cuerpo) {
    var ls = locales();
    var i = ls.findIndex(function (l) { return l.id === id; });
    if (i < 0) return json({ error: 'Ese local no es tuyo' }, 404);
    var nombre = String(cuerpo.nombre || ls[i].nombre).trim();
    if (ls.some(function (l, j) {
      return j !== i && l.nombre.toLowerCase() === nombre.toLowerCase();
    })) {
      return json({ error: 'Ya tenés un local con ese nombre' }, 409);
    }
    ls[i].nombre = nombre;
    if (/^#[0-9a-fA-F]{6}$/.test(String(cuerpo.color || ''))) ls[i].color = cuerpo.color;
    guardarLocales(ls);
    return json({ success: true, local: true });
  }

  function borrarLocal(id) {
    guardarLocales(locales().filter(function (l) { return l.id !== id; }));
    guardarManuales(manualesLista().filter(function (x) { return x.store_id !== id; }));
    return json({ success: true, local: true });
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
