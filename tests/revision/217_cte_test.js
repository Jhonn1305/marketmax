// Compara el SELECT actual con una version con CTE agregada.
const path = require('path');
const Database = require(path.join('D:', 'Escritorio', 'MARKETMAX', 'app', 'node_modules', 'better-sqlite3'));
const db = new Database(path.join('D:', 'Escritorio', 'MARKETMAX', 'db', 'marketmax.db'), { readonly: true });

function m(n, fn) { const t = Date.now(); const r = fn(); console.log(n.padEnd(46), (Date.now() - t) + ' ms'); return r; }

const SUP = "('vea','coto','jumbo','carrefour','atomo')";
const filtro = `AND sp.store_id IN ${SUP}`;
const minP = `(SELECT MIN(sp.price) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const maxP = `(SELECT MAX(sp.price) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const nSup = `(SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtro})`;
const difExpr = `CASE WHEN ${minP} > 0 AND ${maxP} > ${minP} THEN 1.0 - (${minP} * 1.0 / ${maxP}) ELSE 0 END`;

// ACTUAL
const ACTUAL = `
SELECT p.ean, p.name, ${difExpr} AS dif
FROM products p
WHERE p.quarantine = 0 AND p.name != 'Sin nombre'
  AND EXISTS (SELECT 1 FROM store_prices sp WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL AND sp.store_id IN ${SUP})
  AND ${nSup} >= 2
ORDER BY ${difExpr} DESC, p.name
LIMIT 50`;

// CON CTE: se agrega una sola vez, sin subconsultas por fila.
const CTE = `
WITH precio AS (
  SELECT sp.ean,
         MIN(sp.price) AS mn,
         MAX(sp.price) AS mx,
         COUNT(DISTINCT sp.store_id) AS ns
  FROM store_prices sp
  WHERE sp.available = 1 AND sp.price IS NOT NULL AND sp.store_id IN ${SUP}
  GROUP BY sp.ean
)
SELECT p.ean, p.name,
       CASE WHEN pr.mn > 0 AND pr.mx > pr.mn THEN 1.0 - (pr.mn * 1.0 / pr.mx) ELSE 0 END AS dif
FROM products p
JOIN precio pr ON pr.ean = p.ean
WHERE p.quarantine = 0 AND p.name != 'Sin nombre' AND pr.ns >= 2
ORDER BY dif DESC, p.name
LIMIT 50`;

const a = m('ACTUAL (subconsultas por fila)', () => db.prepare(ACTUAL).all());
const c = m('CTE agregada', () => db.prepare(CTE).all());
console.log('\nmismas filas:', a.length === c.length, '| mismos ean:',
  JSON.stringify(a.map(x => x.ean)) === JSON.stringify(c.map(x => x.ean)));

const plan = db.prepare('EXPLAIN QUERY PLAN ' + CTE).all();
console.log('\n=== plan CTE ===');
for (const p of plan) console.log('  ', p.detail);
