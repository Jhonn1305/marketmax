// Mide el SELECT de filas (con las subconsultas de dif) tal cual lo arma el server.
const path = require('path');
const Database = require(path.join('D:', 'Escritorio', 'MARKETMAX', 'app', 'node_modules', 'better-sqlite3'));
const db = new Database(path.join('D:', 'Escritorio', 'MARKETMAX', 'db', 'marketmax.db'), { readonly: true });

const SUP = "('vea','coto','jumbo','carrefour','atomo')";
const filtro = `AND sp.store_id IN ${SUP}`;
const minP = `(SELECT MIN(sp.price) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const maxP = `(SELECT MAX(sp.price) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const nSup = `(SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const difExpr = `CASE WHEN ${minP} > 0 AND ${maxP} > ${minP} THEN 1.0 - (${minP} * 1.0 / ${maxP}) ELSE 0 END`;

function m(n, fn) { const t = Date.now(); const r = fn(); console.log(n.padEnd(52), (Date.now() - t) + ' ms'); return r; }

const base = `FROM products p WHERE p.quarantine = 0 AND p.name != 'Sin nombre'
  AND EXISTS (SELECT 1 FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1
              AND sp.price IS NOT NULL AND sp.store_id IN ${SUP})
  AND ${nSup} >= 2`;

m('50 filas SIN subconsultas de dif', () => db.prepare(
  `SELECT p.ean, p.name, p.brand ${base} ORDER BY p.name LIMIT 50`).all().length);

m('50 filas CON dif (como hoy)', () => db.prepare(
  `SELECT p.ean, p.name, ${difExpr} AS dif ${base} ORDER BY ${difExpr} DESC, p.name LIMIT 50`).all().length);

m('solo el WHERE con nSup (sin select)', () => db.prepare(
  `SELECT COUNT(*) c ${base}`).get().c);

const plan = db.prepare(`EXPLAIN QUERY PLAN SELECT p.ean, p.name, ${difExpr} AS dif ${base} ORDER BY ${difExpr} DESC, p.name LIMIT 50`).all();
console.log('\n=== plan ===');
for (const p of plan) console.log('  ', p.detail);
