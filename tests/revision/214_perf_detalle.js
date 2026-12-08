// Perfila las consultas caras de /api/products y /api/categories.
const path = require('path');
const Database = require(path.join('D:', 'Escritorio', 'MARKETMAX', 'app', 'node_modules', 'better-sqlite3'));
const db = new Database(path.join('D:', 'Escritorio', 'MARKETMAX', 'db', 'marketmax.db'), { readonly: true });

function m(nombre, fn) {
  const t = Date.now();
  const r = fn();
  console.log(nombre.padEnd(48), (Date.now() - t) + ' ms');
  return r;
}

const SUPERS = "('vea','coto','jumbo','carrefour','atomo')";

m('COUNT simple con stock', () => db.prepare(
  `SELECT COUNT(*) FROM products p WHERE p.quarantine=0 AND p.name!='Sin nombre'
   AND EXISTS(SELECT 1 FROM store_prices sp WHERE sp.ean=p.ean AND sp.available=1 AND sp.price IS NOT NULL)`
).get());

m('COUNT con 5 supers', () => db.prepare(
  `SELECT COUNT(*) FROM products p WHERE p.quarantine=0 AND p.name!='Sin nombre'
   AND EXISTS(SELECT 1 FROM store_prices sp WHERE sp.ean=p.ean AND sp.available=1
   AND sp.price IS NOT NULL AND sp.store_id IN ${SUPERS})`
).get());

m('50 filas con dif (4 subconsultas c/u)', () => db.prepare(
  `SELECT p.ean, p.name,
     (SELECT MIN(sp.price) FROM store_prices sp WHERE sp.ean=p.ean AND sp.available=1 AND sp.price IS NOT NULL) mn,
     (SELECT MAX(sp.price) FROM store_prices sp WHERE sp.ean=p.ean AND sp.available=1 AND sp.price IS NOT NULL) mx,
     (SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp WHERE sp.ean=p.ean AND sp.available=1 AND sp.price IS NOT NULL) ns
   FROM products p WHERE p.quarantine=0 LIMIT 50`
).all());

const cats = m('traer TODAS las cats (api/categories)', () => db.prepare(
  `SELECT cats FROM products WHERE cats IS NOT NULL AND cats != '[]'`
).all());
console.log('   filas de cats:', cats.length);

m('lo mismo con COUNT agrupado por cats', () => db.prepare(
  `SELECT cats, COUNT(*) n FROM products WHERE cats IS NOT NULL AND cats != '[]'
   GROUP BY cats ORDER BY n DESC`
).all());

// El indice de escritura: cuantos indices hay en store_prices
console.log();
console.log('indices en store_prices:', db.prepare(
  "SELECT COUNT(*) c FROM sqlite_master WHERE type='index' AND tbl_name='store_prices'"
).get().c);
