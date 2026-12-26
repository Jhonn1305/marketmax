'use strict';

// Arma la DB runtime de la app desde la base (sin ofertas) + shards por tienda.
// Uso: electron --run-as-node preparar_runtime.js --base base.db --shards dir --out catalogo.db
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const Database = require('better-sqlite3');

function opcion(nombre) {
  const i = process.argv.indexOf('--' + nombre);
  return i >= 0 ? process.argv[i + 1] : null;
}

function norm(s) {
  return String(s == null ? '' : s).normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

function main() {
  const base = opcion('base');
  const shardsDir = opcion('shards');
  const out = opcion('out');
  if (!base || !shardsDir || !out) {
    throw new Error('faltan --base, --shards o --out');
  }
  if (!fs.existsSync(base)) throw new Error('no existe base: ' + base);
  if (!fs.existsSync(shardsDir)) throw new Error('no existe dir de shards: ' + shardsDir);
  try { fs.unlinkSync(out); } catch (_) {}
  fs.copyFileSync(base, out);

  const db = new Database(out);
  const insPrecio = db.prepare(
    'INSERT OR REPLACE INTO store_prices(ean,store_id,price,unit_price,link,available,discount,updated_at,sku) ' +
    'VALUES(?,?,?,?,?,?,?,?,?)'
  );
  const insCaida = db.prepare(
    'INSERT OR REPLACE INTO product_caidas(ean,dias,store_id,caida) VALUES(?,?,?,?)'
  );
  const insAct = db.prepare(
    'INSERT OR REPLACE INTO actualizacion(store_id,fecha,puntos,al_dia) VALUES(?,?,?,?)'
  );
  let nShards = 0;
  let nPrecios = 0;
  let nCaidas = 0;
  try {
    db.pragma('journal_mode = OFF');
    db.pragma('synchronous = OFF');
    db.pragma('temp_store = MEMORY');
    db.exec('BEGIN');
    for (const nombre of fs.readdirSync(shardsDir).sort()) {
      if (!/^tienda-.+-precios\.json(\.gz)?$/.test(nombre)) continue;
      const ruta = path.join(shardsDir, nombre);
      const crudo = fs.readFileSync(ruta);
      const shard = JSON.parse((nombre.endsWith('.gz') ? zlib.gunzipSync(crudo) : crudo).toString('utf8'));
      const sid = String(shard.tienda || '');
      if (!sid) continue;
      nShards++;
      const fecha = shard.fecha_datos || null;
      for (const [ean, porSid] of Object.entries(shard.precios || {})) {
        if (!porSid || !porSid[sid]) continue;
        const v = porSid[sid];
        insPrecio.run(
          String(ean), sid, v.price == null ? null : v.price,
          v.unit_price == null ? null : v.unit_price,
          v.link == null ? null : v.link,
          v.available ? 1 : 0,
          v.discount == null ? null : v.discount,
          fecha,
          v.sku == null ? null : v.sku
        );
        nPrecios++;
      }
      for (const [ean, ventanas] of Object.entries(shard.caidas || {})) {
        for (const [dias, valor] of Object.entries(ventanas || {})) {
          const v = Number(valor) || 0;
          if (v <= 0) continue;
          insCaida.run(String(ean), Number(dias), sid, v);
          nCaidas++;
        }
      }
      for (const [sidAct, a] of Object.entries(shard.actualizacion || {})) {
        if (!a || typeof a !== 'object') continue;
        insAct.run(String(sidAct), a.fecha || null, Number(a.puntos) || 0, a.al_dia ? 1 : 0);
      }
    }

    // El FTS incluye el nombre de los links (busqueda por nombre de cadena).
    // Se reconstruye al final para no duplicar links de tiendas no cargadas.
    db.exec('DELETE FROM products_fts');
    const porEan = new Map();
    for (const l of db.prepare(
      "SELECT ean,link FROM store_prices WHERE link IS NOT NULL AND link != ''"
    ).all()) {
      if (!porEan.has(l.ean)) porEan.set(l.ean, []);
      porEan.get(l.ean).push(String(l.link));
    }
    const insFts = db.prepare(
      'INSERT INTO products_fts(ean,name,brand,links) VALUES(?,?,?,?)'
    );
    for (const f of db.prepare(
      "SELECT ean,name,brand FROM products WHERE name != 'Sin nombre'"
    ).all()) {
      const links = (porEan.get(f.ean) || []).join(' ');
      insFts.run(String(f.ean), norm(f.name), norm(f.brand), links + ' ' + String(f.ean));
    }
    db.exec('COMMIT');
    db.exec('ANALYZE');
  } catch (e) {
    try { db.exec('ROLLBACK'); } catch (_) {}
    db.close();
    try { fs.unlinkSync(out); } catch (_) {}
    throw e;
  }
  db.close();
  console.log(JSON.stringify({ ok: true, shards: nShards, precios: nPrecios, caidas: nCaidas }));
}

try {
  main();
} catch (e) {
  console.error(e && e.stack ? e.stack : String(e));
  process.exit(1);
}
