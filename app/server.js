const express = require('express');
const Database = require('better-sqlite3');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');

const DEFAULT_DB = path.join(__dirname, '..', 'db', 'marketmax.db');
const DB_PATH = path.resolve(process.env.MARKETMAX_DB || DEFAULT_DB);
const LOGS_DIR = path.join(__dirname, '..', 'logs');

if (!fs.existsSync(LOGS_DIR)) fs.mkdirSync(LOGS_DIR);

let db;
try {
  db = new Database(DB_PATH, { readonly: false, fileMustExist: true });
  db.exec(`
    CREATE TABLE IF NOT EXISTS reports (
      id INTEGER PRIMARY KEY AUTOINCREMENT, ean TEXT, name TEXT, reason TEXT, details TEXT, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS custom_products (
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, brand TEXT, ean TEXT, supermarket TEXT, price REAL, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions (
      token TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS watchlist (
      user_id INTEGER NOT NULL,
      ean TEXT NOT NULL,
      list_name TEXT NOT NULL DEFAULT 'General',
      note TEXT,
      created_at TEXT NOT NULL,
      PRIMARY KEY (user_id, list_name, ean)
    );
    CREATE INDEX IF NOT EXISTS idx_watchlist_user ON watchlist(user_id);
  `);

  // Migracion: columna para el auto-login por codigo (ver /api/acceso).
  // SQLite no tiene "ADD COLUMN IF NOT EXISTS", asi que comprobamos antes.
  const cols = db.prepare('PRAGMA table_info(users)').all().map(c => c.name);
  if (!cols.includes('access_hash')) {
    db.exec('ALTER TABLE users ADD COLUMN access_hash TEXT');
  }

  // Migracion: vencimiento de sesion (ver DIAS_SESION / DIAS_RECORDAR).
  const scols = db.prepare('PRAGMA table_info(sessions)').all().map(c => c.name);
  if (!scols.includes('expires_at')) {
    db.exec('ALTER TABLE sessions ADD COLUMN expires_at TEXT');
    // Las sesiones que ya existian se les da el plazo largo.
    db.exec("UPDATE sessions SET expires_at = datetime('now', '+30 days') WHERE expires_at IS NULL");
  }

  // Migracion: autor del reporte. Los reportes viejos quedan sin dueno.
  const rcols = db.prepare('PRAGMA table_info(reports)').all().map(c => c.name);
  if (!rcols.includes('user_id')) {
    db.exec('ALTER TABLE reports ADD COLUMN user_id INTEGER');
  }
  if (!rcols.includes('username')) {
    db.exec('ALTER TABLE reports ADD COLUMN username TEXT');
  }
} catch (err) {
  console.error(`No se pudo abrir ${DB_PATH}: ${err.message}`);
  process.exit(1);
}

const app = express();
// Cloudflare Tunnel adelante: confiamos en el proxy para leer la IP real.
app.set('trust proxy', true);
app.use(express.json({ limit: '32kb' }));
app.use(express.static(path.join(__dirname, 'public')));

// ---------------- RATE LIMITING ----------------
// Ventana deslizante en memoria: alcanza para un server de una sola instancia.
const buckets = new Map();

function rateLimit({ windowMs, max, key }) {
  return (req, res, next) => {
    const nowMs = Date.now();
    const id = `${key}:${req.ip}`;
    let hits = buckets.get(id);

    if (!hits || nowMs - hits.start > windowMs) {
      hits = { start: nowMs, count: 0 };
      buckets.set(id, hits);
    }

    hits.count += 1;

    if (hits.count > max) {
      const retry = Math.ceil((hits.start + windowMs - nowMs) / 1000);
      res.set('Retry-After', String(Math.max(retry, 1)));
      return res.status(429).json({ error: 'Demasiados intentos. Esperá un minuto.' });
    }

    next();
  };
}

// Limpieza periódica para que el Map no crezca sin límite.
setInterval(() => {
  const nowMs = Date.now();
  for (const [id, hits] of buckets) {
    if (nowMs - hits.start > 60 * 60 * 1000) buckets.delete(id);
  }
}, 10 * 60 * 1000).unref();

const loginLimiter = rateLimit({ windowMs: 15 * 60 * 1000, max: 10, key: 'login' });
const registerLimiter = rateLimit({ windowMs: 60 * 60 * 1000, max: 5, key: 'register' });
const apiLimiter = rateLimit({ windowMs: 60 * 1000, max: 300, key: 'api' });

// ---------------- AUTH ----------------
const now = () => new Date().toISOString();

function hashPassword(password) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(password, salt, 64).toString('hex');
  return `${salt}:${hash}`;
}

function verifyPassword(password, stored) {
  const [salt, hash] = String(stored).split(':');
  if (!salt || !hash) return false;
  const test = crypto.scryptSync(password, salt, 64);
  const expected = Buffer.from(hash, 'hex');
  return test.length === expected.length && crypto.timingSafeEqual(test, expected);
}

function newToken() {
  return crypto.randomBytes(32).toString('hex');
}

function userFromRequest(req) {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
  if (!token) return null;
  const session = db.prepare('SELECT user_id, expires_at FROM sessions WHERE token = ?').get(token);
  if (!session) return null;
  // Sesion vencida: se descarta y se borra.
  if (session.expires_at && session.expires_at < new Date().toISOString()) {
    db.prepare('DELETE FROM sessions WHERE token = ?').run(token);
    return null;
  }
  return db.prepare('SELECT id, username FROM users WHERE id = ?').get(session.user_id) || null;
}

function requireUser(req, res, next) {
  const user = userFromRequest(req);
  if (!user) return res.status(401).json({ error: 'No autenticado' });
  req.user = user;
  next();
}

app.post('/api/register', registerLimiter, (req, res) => {
  const username = String(req.body.username || '').trim().toLowerCase();
  const password = String(req.body.password || '');
  if (username.length < 3 || username.length > 32) {
    return res.status(400).json({ error: 'El usuario debe tener entre 3 y 32 caracteres' });
  }
  if (!/^[a-z0-9._-]+$/.test(username)) {
    return res.status(400).json({ error: 'Solo letras, números, punto, guion y guion bajo' });
  }
  if (password.length < 6) {
    return res.status(400).json({ error: 'La contraseña debe tener al menos 6 caracteres' });
  }
  try {
    const info = db.prepare('INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)')
      .run(username, hashPassword(password), now());
    const { token } = crearSesion(info.lastInsertRowid, req.body.recordar === true);
    res.json({ token, username });
  } catch (err) {
    if (String(err.message).includes('UNIQUE')) return res.status(409).json({ error: 'Ese usuario ya existe' });
    res.status(500).json({ error: err.message });
  }
});


// ---------------- SESIONES ----------------
// "Recordar este dispositivo": si el usuario tilda la casilla, la sesion dura
// DIAS_RECORDAR; si no, DIAS_SESION. El navegador ademas decide donde guardar
// el token (localStorage vs sessionStorage), pero el servidor es quien manda:
// un token vencido deja de valer aunque el navegador lo conserve.
const DIAS_SESION = 1;
const DIAS_RECORDAR = 30;
const MS_DIA = 24 * 60 * 60 * 1000;

function crearSesion(userId, recordar) {
  const token = newToken();
  const dias = recordar ? DIAS_RECORDAR : DIAS_SESION;
  const expira = new Date(Date.now() + dias * MS_DIA).toISOString();
  db.prepare(
    'INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)'
  ).run(token, userId, now(), expira);
  return { token, expira };
}

// Borra sesiones vencidas. Se llama seguido; es barato.
function limpiarSesionesVencidas() {
  try {
    db.prepare("DELETE FROM sessions WHERE expires_at IS NOT NULL AND expires_at < ?")
      .run(new Date().toISOString());
  } catch (err) { /* la tabla puede no tener la columna aun */ }
}

app.post('/api/login', loginLimiter, (req, res) => {
  const username = String(req.body.username || '').trim().toLowerCase();
  const password = String(req.body.password || '');
  const recordar = req.body.recordar === true;
  const user = db.prepare('SELECT * FROM users WHERE username = ?').get(username);
  if (!user || !verifyPassword(password, user.password_hash)) {
    return res.status(401).json({ error: 'Usuario o contraseña incorrectos' });
  }
  const { token } = crearSesion(user.id, recordar);
  res.json({ token, username: user.username, recordar });
});

app.post('/api/logout', (req, res) => {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
  if (token) db.prepare('DELETE FROM sessions WHERE token = ?').run(token);
  res.json({ success: true });
});

app.get('/api/me', requireUser, (req, res) => {
  res.json({ username: req.user.username });
});

// ---------------- AUTO-LOGIN POR CODIGO ----------------
// La URL del tunel cambia todos los dias, y el navegador guarda la sesion
// por dominio: con la URL cambiando, habria que loguearse cada vez.
// Solucion: el .bat abre la pagina con ?acceso=<codigo>. La pagina canjea el
// codigo por un token y lo guarda. El codigo sale del config.txt de cada
// persona y no reemplaza a la contraseña: es un atajo para esa PC.
function codigoValido(codigo) {
  if (!codigo || typeof codigo !== 'string') return null;
  // El codigo es "<usuario>-<secreto>". El secreto se guarda hasheado.
  const i = codigo.lastIndexOf('-');
  if (i <= 0) return null;
  const username = codigo.slice(0, i);
  const secreto = codigo.slice(i + 1);
  const user = db.prepare('SELECT * FROM users WHERE username = ?').get(username);
  if (!user || !user.access_hash) return null;
  const intento = crypto.createHash('sha256').update(secreto).digest('hex');
  const guardado = Buffer.from(user.access_hash, 'hex');
  const calculado = Buffer.from(intento, 'hex');
  if (guardado.length !== calculado.length) return null;
  if (!crypto.timingSafeEqual(guardado, calculado)) return null;
  return user;
}

app.post('/api/acceso', (req, res) => {
  const user = codigoValido(String(req.body.codigo || ''));
  if (!user) return res.status(401).json({ error: 'Código de acceso inválido' });
  const { token } = crearSesion(user.id, req.body.recordar !== false);
  res.json({ token, username: user.username });
});

// ---------------- WATCHLIST ----------------
app.get('/api/watchlist', requireUser, (req, res) => {
  const rows = db.prepare(`
    SELECT w.ean, w.list_name, w.note, w.created_at, p.name, p.brand
    FROM watchlist w
    LEFT JOIN products p ON p.ean = w.ean
    WHERE w.user_id = ?
    ORDER BY w.created_at DESC
  `).all(req.user.id);
  const eans = rows.map(r => r.ean);
  const precios = preciosDe(eans);
  res.json(rows.map(r => ({ ...r, prices: precios[r.ean] || {} })));
});

app.post('/api/watchlist', requireUser, (req, res) => {
  const ean = String(req.body.ean || '').trim();
  const listName = String(req.body.list_name || 'General').trim() || 'General';
  const note = req.body.note == null ? null : String(req.body.note);
  if (!ean) return res.status(400).json({ error: 'Falta el EAN' });
  db.prepare(`
    INSERT INTO watchlist (user_id, ean, list_name, note, created_at)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(user_id, list_name, ean) DO UPDATE SET note = excluded.note
  `).run(req.user.id, ean, listName, note, now());
  res.json({ success: true });
});

app.delete('/api/watchlist/:ean', requireUser, (req, res) => {
  const listName = req.query.list_name ? String(req.query.list_name) : null;
  if (listName) {
    db.prepare('DELETE FROM watchlist WHERE user_id = ? AND ean = ? AND list_name = ?')
      .run(req.user.id, req.params.ean, listName);
  } else {
    db.prepare('DELETE FROM watchlist WHERE user_id = ? AND ean = ?').run(req.user.id, req.params.ean);
  }
  res.json({ success: true });
});

// ---------------- DATOS ----------------
// Supermercados activos, en el orden en que se muestran.
const SUPERS = () => db.prepare(
  'SELECT id, nombre, color, orden FROM stores WHERE activo = 1 ORDER BY orden'
).all();

// Precios de varios EANs de una sola vez: { ean: { vea: {...}, coto: {...} } }
// Una consulta por vez y no N+1, porque la watchlist puede traer 200.
function preciosDe(eans) {
  if (!eans || !eans.length) return {};
  const vistos = [...new Set(eans)];
  const ph = vistos.map(() => '?').join(',');
  const filas = db.prepare(`
    SELECT ean, store_id, price, unit_price, link, available, discount
    FROM store_prices WHERE ean IN (${ph})
  `).all(...vistos);
  const out = {};
  for (const f of filas) {
    (out[f.ean] = out[f.ean] || {})[f.store_id] = {
      price: f.price, unit_price: f.unit_price, link: f.link,
      available: f.available, discount: f.discount,
      tipo_dto: tipoDescuento(f.discount),
    };
  }
  return out;
}

// El descuento "N%Dto" es un precio; 2x1/3x2/2da/Pago son condicionales y no
// cambian el precio de una unidad. Se separan porque el switch de promos
// "Sin promos" tiene que saber que descuento es real y cual no.
const DTO_DIRECTO = /^\s*-?\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:dto)?\s*$/i;
const DTO_CONDICIONAL = /x\d+$|\d+\s*2da$|pagos?\s/i;

function tipoDescuento(texto) {
  if (!texto) return null;
  const t = String(texto).trim();
  if (DTO_CONDICIONAL.test(t)) return 'condicional';
  if (DTO_DIRECTO.test(t)) return 'directo';
  return null;
}

// Precio que se usa para comparar segun el modo de promos.
//   'off'      -> como esta hoy (con promo)
//   'promos'   -> solo filas con promo, precio con promo
//   'sin'      -> precio de lista (se ignora toda oferta)
function precioSegunModo(fila, modo) {
  if (!fila || fila.price == null) return null;
  if (modo === 'sin' && fila.list_price != null) return fila.list_price;
  return fila.price;
}

// Ganador de un producto: el super mas barato con stock, entre los supers
// que la pagina tiene tildados. Devuelve { store_id, price, difference } o null.
function ganador(prices, supers) {
  const activos = supers && supers.length ? supers : null;
  const conStock = Object.entries(prices || {})
    .filter(([sid, v]) => v && v.price != null && v.available
                          && (!activos || activos.includes(sid)))
    .sort((a, b) => a[1].price - b[1].price);
  if (!conStock.length) return null;
  const [store_id, v] = conStock[0];
  const max = Math.max(...conStock.map(([, x]) => x.price));
  return {
    store_id,
    price: v.price,
    n_supers: conStock.length,
    difference: conStock.length > 1 ? (max - v.price) / max : 0,
  };
}

// ---------------- CERTIFICACION SEPA ----------------
// SEPA (Precios Claros) es una segunda fuente oficial que se usa solo para
// certificar lo que ya scrapeamos. `db/sepa.py` llena la tabla `sepa_checks`.
db.exec(`
  CREATE TABLE IF NOT EXISTS sepa_checks (
    ean           TEXT NOT NULL,
    store_id      TEXT NOT NULL,
    fecha         TEXT NOT NULL,
    estado        TEXT NOT NULL,
    precio_sepa   REAL,
    precio_nuestro REAL,
    sepa_desc     TEXT,
    racha         INTEGER DEFAULT 0,
    PRIMARY KEY (ean, store_id)
  );
`);

// Resumen para el panel de estado y para el semaforo.
app.get('/api/sepa', (req, res) => {
  const hoy = now().split('T')[0];
  const tot = db.prepare(`
    SELECT estado, COUNT(*) n, COUNT(DISTINCT ean) eans
    FROM sepa_checks GROUP BY estado
  `).all();
  const resumen = { ok: 0, difiere: 0, no_esta: 0 };
  let eans = 0;
  for (const r of tot) { resumen[r.estado] = r.eans; eans += r.eans; }
  const conPrecio = db.prepare(
    'SELECT COUNT(DISTINCT ean) n FROM store_prices WHERE price IS NOT NULL'
  ).get().n;
  const hoyN = db.prepare(
    'SELECT COUNT(DISTINCT ean) n FROM sepa_checks WHERE fecha = ?'
  ).get(hoy).n;
  const racha = db.prepare(`
    SELECT ean, store_id, racha, estado, precio_nuestro, precio_sepa
    FROM sepa_checks WHERE racha >= 3 ORDER BY racha DESC, ean LIMIT 50
  `).all();
  res.json({
    verificados: eans, con_precio: conPrecio,
    cobertura: conPrecio ? Math.round((eans / conPrecio) * 100) : 0,
    hoy: hoyN, resumen, racha_3_dias: racha,
  });
});

// Estado de certificacion de una lista de EANs (para el badge de la tabla).
app.get('/api/sepa/checks', (req, res) => {
  const eans = (req.query.eans || '').split(',').map(s => s.trim()).filter(Boolean);
  if (!eans.length) return res.json({});
  const ph = eans.map(() => '?').join(',');
  const filas = db.prepare(
    `SELECT ean, store_id, estado, racha FROM sepa_checks WHERE ean IN (${ph})`
  ).all(...eans);
  const out = {};
  for (const f of filas) {
    const o = (out[f.ean] = out[f.ean] || { estado: 'ok', racha: 0 });
    // Si un super dice "difiere", el producto entero no esta certificado.
    if (f.estado === 'difiere' || (f.estado === 'no_esta' && o.estado === 'ok')) {
      o.estado = f.estado;
    }
    o.racha = Math.max(o.racha, f.racha || 0);
  }
  res.json(out);
});
// Fechas que existen en el historico. La pagina las usa para no ofrecer
// ventanas de comparacion que caerian fuera de los datos.
app.get('/api/history_range', (req, res) => {
  const r = db.prepare(
    'SELECT MIN(date) desde, MAX(date) hasta, COUNT(DISTINCT date) dias FROM price_history'
  ).get();
  res.json(r || { desde: null, hasta: null, dias: 0 });
});
app.get('/api/stores', (req, res) => {
  res.json(SUPERS());
});

app.get('/api/stats', (req, res) => {
  // Los "Sin nombre" se guardan pero no se muestran: no cuentan aca.
  const total = db.prepare(
    "SELECT COUNT(*) c FROM products WHERE name != 'Sin nombre'").get().c;
  // Comparable = tiene precio en 2+ supers. Funciona igual con 2 o con 5.
  const comp = db.prepare(`
    SELECT COUNT(*) c FROM (
      SELECT sp.ean FROM store_prices sp
      JOIN products p ON p.ean = sp.ean
      WHERE sp.price IS NOT NULL AND p.name != 'Sin nombre'
      GROUP BY sp.ean HAVING COUNT(*) >= 2)
  `).get().c;
  const upd = db.prepare('SELECT MAX(updated_at) u FROM products').get().u;
  res.json({ total, comparables: comp, updated_at: upd, stores: SUPERS() });
});

app.get('/api/health', (req, res) => {
  // Un super esta sano si tiene muchos productos con stock. Si trajo poco o
  // nada, el semaforo tiene que avisar antes de que la mama vea la pagina vacia.
  const filas = db.prepare(`
    SELECT store_id, COUNT(*) c FROM store_prices WHERE available = 1 GROUP BY store_id
  `).all();
  const conteo = Object.fromEntries(filas.map(f => [f.store_id, f.c]));
  const salida = {};
  for (const s of SUPERS()) {
    const n = conteo[s.id] || 0;
    salida[s.id] = {
      nombre: s.nombre,
      status: n > 1000 ? 'ok' : (n > 0 ? 'warning' : 'error'),
      total: n,
    };
  }
  res.json(salida);
});

// URL publica del tunel. arrancar.bat la deja en logs/url_publica.txt,
// asi MiMama.bat puede pedirla por red sin adivinar.
app.get('/api/ping', (req, res) => {
  let url = null;
  try {
    const f = path.join(LOGS_DIR, 'url_publica.txt');
    if (fs.existsSync(f)) url = fs.readFileSync(f, 'utf8').trim() || null;
  } catch (err) { url = null; }
  res.json({ ok: true, url, local: 'http://localhost:3000' });
});

// Links a la ficha del producto en cada super. Va aparte del historial
// porque el historial solo guarda precios: con links ahi, el boton del modal
// quedaba con href vacio y el clic recargaba MarketMax.
app.get('/api/product_links/:ean', (req, res) => {
  const filas = db.prepare(`
    SELECT store_id, link, price, available FROM store_prices WHERE ean = ?
  `).all(req.params.ean);
  const out = {};
  for (const f of filas) {
    out[f.store_id] = { link: f.link, price: f.price, available: f.available };
  }
  res.json(out);
});

app.get('/api/history/:ean', (req, res) => {
  const filas = db.prepare(`
    SELECT date, store_id, price, unit_price, available
    FROM price_history WHERE ean = ? ORDER BY date ASC
  `).all(req.params.ean);
  // Se devuelve una fila por fecha con los precios agrupados por super, que es
  // lo que necesita el grafico. Agregar un super no cambia la forma.
  const porFecha = new Map();
  for (const f of filas) {
    if (!porFecha.has(f.date)) porFecha.set(f.date, { date: f.date, prices: {} });
    porFecha.get(f.date).prices[f.store_id] = {
      price: f.price, available: f.available,
    };
  }
  res.json([...porFecha.values()]);
});

// Reportes: requieren sesion. Cada reporte queda asociado a quien lo mando,
// asi un invitado no puede escribir en la base.
app.post('/api/report', requireUser, (req, res) => {
  const { ean, name, reason, details } = req.body;
  try {
    db.prepare(`INSERT INTO reports (ean, name, reason, details, created_at, user_id, username)
                VALUES (?, ?, ?, ?, ?, ?, ?)`)
      .run(ean, name, reason, details || '', now(), req.user.id, req.user.username);
    res.json({ success: true });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Endpoint para agregar producto manual (ej. Oscar David)
// Producto manual: tambien escribe en la base, asi que requiere sesion.
app.post('/api/manual_product', requireUser, (req, res) => {
  const { name, brand, ean, supermarket, price } = req.body;
  const finalEan = ean || `manual_${Date.now()}`;
  // El super tiene que existir: si no, la fila quedaria huerfana en store_prices.
  const store = db.prepare('SELECT id FROM stores WHERE id = ?').get(String(supermarket || ''));
  if (!store) return res.status(400).json({ error: 'Supermercado desconocido' });

  try {
    const ts = now();
    db.prepare(`
      INSERT INTO products (ean, name, brand, updated_at, quarantine)
      VALUES (?, ?, ?, ?, 0)
      ON CONFLICT(ean) DO UPDATE SET name=excluded.name, brand=excluded.brand,
        updated_at=excluded.updated_at
    `).run(finalEan, name || 'Sin nombre', brand || '', ts);

    db.prepare(`
      INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, updated_at)
      VALUES (?, ?, ?, ?, NULL, 1, ?)
      ON CONFLICT(ean, store_id) DO UPDATE SET
        price=excluded.price, unit_price=excluded.unit_price,
        available=1, updated_at=excluded.updated_at
    `).run(finalEan, store.id, price, price, ts);

    // Historial del dia: una fila por ean+super.
    const today = ts.split('T')[0];
    db.prepare(`
      INSERT INTO price_history (ean, date, store_id, price, unit_price, available)
      VALUES (?, ?, ?, ?, ?, 1)
      ON CONFLICT(ean, date, store_id) DO UPDATE SET
        price=excluded.price, unit_price=excluded.unit_price, available=1
    `).run(finalEan, today, store.id, price, price);

    res.json({ success: true, ean: finalEan });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

app.get('/api/categories', (req, res) => {
  const rows = db.prepare("SELECT cats FROM products WHERE cats IS NOT NULL AND cats != '[]'").all();
  const counts = {};
  for (const r of rows) {
    try {
      const cats = JSON.parse(r.cats);
      const top = (cats[cats.length - 1] || '').replace(/^\/|\/$/g, '').split('/')[0];
      if (top) counts[top] = (counts[top] || 0) + 1;
    } catch {}
  }
  res.json(Object.entries(counts).sort((a, b) => b[1] - a[1]));
});

app.get('/api/products', apiLimiter, (req, res) => {
  const q = (req.query.q || '').trim();
  const cat = (req.query.cat || '').trim();
  const winner = req.query.winner || '';
  const audit = req.query.quarantine === '1';
  // Supers a tener en cuenta (checkboxes de la leyenda) y modo de promos.
  // Sin `supers` se usan TODOS los activos. Antes, las vistas que dependen de
  // supers (exclusivos, diferencias, empates) devolvian 0 filas si faltaba.
  const pedidos = (req.query.supers || '').split(',').map(s => s.trim()).filter(Boolean);
  const supersPedidos = pedidos.length ? pedidos : SUPERS().map(s => s.id);
  const modoPromos = ['sin', 'promos', 'off'].includes(req.query.promos) ? req.query.promos : 'off';
  const eans = req.query.eans ? req.query.eans.split(',') : null;
  const limit = Math.min(parseInt(req.query.limit) || 50, 200);
  const offset = parseInt(req.query.offset) || 0;

  // 🔥 Si viene una lista de EANs (Watchlist), los buscamos a todos sin límite
  if (eans && eans.length > 0) {
    const ph = eans.map(() => '?').join(',');
    const rows = db.prepare(`
      SELECT ean, name, brand, cats, quarantine_reason, updated_at
      FROM products WHERE ean IN (${ph}) AND name != 'Sin nombre'
    `).all(eans);
    const precios = preciosDe(eans);
    return res.json({
      total: rows.length,
      rows: rows.map(r => ({ ...r, prices: precios[r.ean] || {}, winner: ganador(precios[r.ean]) })),
    });
  }

  const where = [];
  const params = { limit, offset };

  if (audit) {
    where.push('p.quarantine = 1');
  } else {
    where.push('p.quarantine = 0');
    // Los productos que entraron sin nombre se guardan igual (con su EAN) pero
    // no se muestran: la fila de la pagina no tiene como identificarse.
    where.push("p.name != 'Sin nombre'");
    // Solo productos que tienen stock en al menos un super.
    where.push(`EXISTS (SELECT 1 FROM store_prices sp
                        WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL)`);
  }

  if (q) { where.push('(p.name LIKE @q OR p.brand LIKE @q)'); params.q = `%${q}%`; }
  if (cat) { where.push('p.cats LIKE @cat'); params.cat = `%${cat}%`; }

  // Solo los supers tildados cuentan para "tiene stock" y para el ganador.
  if (supersPedidos.length) {
    const ph = supersPedidos.map((_, i) => `@sp${i}`).join(',');
    supersPedidos.forEach((s, i) => { params[`sp${i}`] = s; });
    if (!audit) {
      where.push(`EXISTS (SELECT 1 FROM store_prices sp
                          WHERE sp.ean = p.ean AND sp.available = 1
                            AND sp.price IS NOT NULL AND sp.store_id IN (${ph}))`);
    }
    // "Solo promos": el producto tiene que tener oferta en algun super tildado.
    if (modoPromos === 'promos') {
      where.push(`EXISTS (SELECT 1 FROM store_prices sp
                          WHERE sp.ean = p.ean AND sp.available = 1
                            AND sp.discount IS NOT NULL AND sp.store_id IN (${ph}))`);
    }
  }

  // Ganador: el super mas barato con stock. Con 2 supers da el mismo resultado
  // que antes; con 4 o 5 sigue funcionando sin tocar esta consulta.
  if (winner === 'vea' || winner === 'coto' || winner === 'tie' || winner.startsWith('s:')) {
    const otro = winner.startsWith('s:') ? winner.slice(2) : null;
    if (otro) {
      // "Gana <super>" pedido desde la pagina: tiene que ser el mas barato con stock.
      where.push(`(SELECT sp.store_id FROM store_prices sp
                   WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL
                   ORDER BY sp.price ASC LIMIT 1) = @winnerStore`);
      params.winnerStore = otro;
    } else {
      // Compatibilidad con los filtros viejos de VEA/COTO/empate.
      const minPrecio = `(SELECT MIN(sp.price) FROM store_prices sp
                          WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL)`;
      const cnt = `(SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp
                    WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL)`;
      if (winner === 'tie') {
        where.push(`${cnt} >= 2`);
        where.push(`(SELECT COUNT(*) FROM store_prices sp
                     WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price = ${minPrecio}) >= 2`);
      } else {
        where.push(`(SELECT sp.store_id FROM store_prices sp
                     WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL
                     ORDER BY sp.price ASC LIMIT 1) = @w`);
        params.w = winner;
      }
    }
  }

  // ---- Modo de vista ----
  // 'diff' : diferencias entre supers (por defecto)
  // 'tie'  : solo productos donde 2+ supers tildados tienen el MISMO precio
  // 'excl' : solo stock en el super pedido (req.query.excl)
  const vista = req.query.vista || 'diff';
  const excl = (req.query.excl || '').trim();

  // Subconsultas reusables: precios con stock, solo de los supers tildados.
  const phSup = supersPedidos.length
    ? supersPedidos.map((_, i) => `@sp${i}`).join(',')
    : '';
  const filtroSupSp = phSup ? `AND sp.store_id IN (${phSup})` : '';
  const minP = `(SELECT MIN(sp.price) FROM store_prices sp
                 WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtroSupSp})`;
  const maxP = `(SELECT MAX(sp.price) FROM store_prices sp
                 WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtroSupSp})`;
  const nSup = `(SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp
                 WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL ${filtroSupSp})`;
  // diferencia = 1 - (barato/caro). 0 si hay un solo super.
  const difExpr = `CASE WHEN ${minP} > 0 AND ${maxP} > ${minP}
                        THEN 1.0 - (${minP} * 1.0 / ${maxP}) ELSE 0 END`;

  let orden = 'p.name ASC';

  // ---- Caidas de precio ----
  // El precio de HOY contra el MAXIMO de los ultimos N dias. Es informativo:
  // no entra en el calculo del ahorro del carrito.
  //   caida = 1 - (hoy / maximo)   > 0 significa que bajo
  let caidaExpr = '0';
  let extraFrom = '';
  if (vista === 'caida') {
    const dias = Math.max(1, Math.min(365, parseInt(req.query.dias) || 30));
    const umbral = Math.max(0, parseFloat(req.query.mincaida) || 0) / 100;
    params.diasAtras = dias;
    params.hoy = new Date().toISOString().slice(0, 10);
    const filtroSupHist = phSup ? `AND ph.store_id IN (${phSup})` : '';
    // El maximo historico se calcula UNA vez por EAN, en una CTE agregada.
    // Con una subconsulta correlacionada por producto tardaba 2,5 s sobre
    // 20.000 productos; asi tarda 0,4 s.
    extraFrom = `JOIN (
        SELECT ph.ean, MAX(ph.price) AS maxp FROM price_history ph
        WHERE ph.available = 1
          AND ph.date >= date(@hoy, '-' || @diasAtras || ' days')
          AND ph.date <= @hoy ${filtroSupHist}
        GROUP BY ph.ean
      ) hg ON hg.ean = p.ean`;
    caidaExpr = `CASE WHEN ${minP} > 0 AND hg.maxp > ${minP}
                       THEN 1.0 - (${minP} * 1.0 / hg.maxp) ELSE 0 END`;
    where.push(`${caidaExpr} > 0`);
    if (umbral > 0) {
      where.push(`${caidaExpr} >= @minCaida`);
      params.minCaida = umbral;
    }
    orden = `${caidaExpr} DESC, p.name ASC`;
  } else if (vista === 'tie') {
    where.push(`${nSup} >= 2`);
    where.push(`(SELECT COUNT(*) FROM store_prices sp
                 WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price = ${minP} ${filtroSupSp}) >= 2`);
  } else if (vista === 'excl') {
    // Exclusivo: tiene stock en UN SOLO super de los tildados.
    // Antes pedia ademas elegir un super concreto, lo que no aportaba nada:
    // si solo hay un super con stock, ya se sabe cual es. Se saco el selector.
    where.push(phSup ? `${nSup} = 1` : '0');  } else {
    // Diferencias: solo los que de verdad tienen diferencia, de mayor a menor.
    const minDif = Math.max(0, parseFloat(req.query.mindif) || 0) / 100;
    where.push(`${nSup} >= 2`);
    if (minDif > 0) {
      where.push(`${difExpr} >= @minDif`);
      params.minDif = minDif;
    }
    orden = `${difExpr} DESC, p.name ASC`;
  }

  const whereSql = where.length ? 'WHERE ' + where.join(' AND ') : '';
  const total = db.prepare(`SELECT COUNT(*) c FROM products p ${extraFrom} ${whereSql}`).get(params).c;

  const rows = db.prepare(`
    SELECT p.ean, p.name, p.brand, p.cats, p.quarantine_reason, p.updated_at,
           ${difExpr} AS dif, ${caidaExpr} AS caida
    FROM products p ${extraFrom} ${whereSql}
    ORDER BY ${orden}
    LIMIT @limit OFFSET @offset
  `).all(params);

// Palabras que no distinguen un producto de otro (conectores y unidades).
const VACIAS_NOMBRE = new Set(('de del la el los las con x por para y gr grs g '
  + 'kg ml cc lt lts cm mm un uni u pack caja bolsa botella envase pote sob')
  .split(' '));

function palabrasClave(nombre) {
  const s = String(nombre || '')
    .normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9 ]+/g, ' ')
    .split(' ')
    .filter(p => p.length >= 3 && !VACIAS_NOMBRE.has(p));
  return new Set(s);
}

// El nombre que publica CADA cadena sale del link del producto (el slug), que
// es la unica fuente por cadena que tenemos en la base.
// COTO usa links tipo `R-00247555-00247555-200` y Carrefour a veces deja solo
// `p`: esos no traen nombre y se descartan (`nombreDesdeLink` devuelve '').
function nombreDesdeLink(link) {
  if (!link) return '';
  let partes = String(link).replace(/\/+$/, '').split('/').filter(Boolean);
  // Carrefour y Jumbo terminan en `.../slug/p`: el ultimo tramo es `p`.
  if (partes.length && /^p$/i.test(partes[partes.length - 1])) partes.pop();
  const slug = partes[partes.length - 1] || '';
  if (!slug) return '';
  // Los links de COTO son codigos: R-00247555-00247555-200. No traen nombre.
  const limpio = slug.replace(/-[0-9a-z]+$/i, '').replace(/-/g, ' ');
  if (!/[a-z]{3,}/i.test(limpio)) return '';
  return limpio;
}

const PARECIDO_MIN = 0.5;    // <50% de palabras en comun = nombres distintos
const PRECIO_MIN = 0.30;     // >30% de diferencia de precio = productos distintos

// Revisa un EAN. Devuelve:
//   conflicto : true si el MISMO EAN tiene nombres distintos Y precios muy
//               distintos. Solo entonces es casi seguro que son dos productos.
//   ganador   : el nombre de la cadena que gana en precio, para poder
//               mostrar ESE nombre en vez del global del EAN.
//   nombres   : {store: nombre} de cada cadena, para el detalle.
function revisarEan(filas) {
  // filas: [{store_id, link, price}]
  const conNombre = [];
  for (const f of filas) {
    const n = nombreDesdeLink(f.link);
    if (n) conNombre.push({ sid: f.store_id, nombre: n, price: f.price });
  }
  const masBarato = filas
    .filter(f => f.price != null)
    .sort((a, b) => a.price - b.price)[0];

  let conflicto = false;
  for (let i = 0; i < conNombre.length; i++) {
    for (let j = i + 1; j < conNombre.length; j++) {
      const a = conNombre[i];
      const b = conNombre[j];
      const wa = palabrasClave(a.nombre);
      const wb = palabrasClave(b.nombre);
      if (!wa.size || !wb.size) continue;
      let comunes = 0;
      for (const p of wa) if (wb.has(p)) comunes++;
      const ratio = comunes / Math.min(wa.size, wb.size);
      if (ratio >= PARECIDO_MIN) continue;
      // Nombres distintos: solo es conflicto si ADEMAS el precio difiere.
      // Sin el chequeo de precio, dos cadenas que escriben distinto el mismo
      // producto darian miles de falsos (medido: 1.344 EAN con nombre
      // distinto, pero solo 547 con precio muy distinto).
      if (a.price && b.price) {
        const dif = Math.abs(a.price - b.price) / Math.max(a.price, b.price);
        if (dif > PRECIO_MIN) conflicto = true;
      }
    }
  }
  return {
    conflicto,
    ganador: masBarato
      ? { store: masBarato.store_id, precio: masBarato.price,
          nombre: nombreDesdeLink(masBarato.link) }
      : null,
  };
}

function revisarEans(eans) {
  if (!eans || !eans.length) return {};
  const ph = eans.map(() => '?').join(',');
  const filas = db.prepare(`
    SELECT ean, store_id, link, price FROM store_prices
    WHERE ean IN (${ph}) AND price IS NOT NULL AND available = 1
  `).all(...eans);
  const porEan = {};
  for (const f of filas) (porEan[f.ean] = porEan[f.ean] || []).push(f);
  const out = {};
  for (const [ean, lista] of Object.entries(porEan)) out[ean] = revisarEan(lista);
  return out;
}

// Variacion del precio base contra el ULTIMO movimiento: el precio de hoy
  // contra el primer precio anterior distinto. Informativo, fuera del ahorro.
  const variaciones = {};
  if (rows.length) {
    const ph = rows.map(() => '?').join(',');
    const hist = db.prepare(`
      SELECT ean, date, MIN(price) AS price FROM price_history
      WHERE available = 1 AND price IS NOT NULL AND ean IN (${ph})
      GROUP BY ean, date ORDER BY ean, date DESC
    `).all(...rows.map(r => r.ean));
    const porEan = {};
    for (const h of hist) (porEan[h.ean] = porEan[h.ean] || []).push(h);
    for (const ean of Object.keys(porEan)) {
      const serie = porEan[ean];          // de mas nueva a mas vieja
      if (serie.length < 2) continue;
      const hoy = serie[0].price;
      const antes = serie.find(x => x.price !== hoy);
      if (!antes || !antes.price) continue;
      variaciones[ean] = ((hoy - antes.price) / antes.price) * 100;
    }
  }

  const precios = preciosDe(rows.map(r => r.ean));
  const revisados = revisarEans(rows.map(r => r.ean));
  res.json({
    total,
    supers: supersPedidos,
    modo_promos: modoPromos,
    rows: rows.map(r => {
      const rev = revisados[r.ean] || {};
      return {
        ...r,
        prices: precios[r.ean] || {},
        winner: ganador(precios[r.ean], supersPedidos),
        variacion: variaciones[r.ean] ?? null,
        caida: r.caida ?? null,
        // El MISMO EAN puede ser dos productos distintos en dos cadenas.
        // Solo se marca cuando ademas del nombre el PRECIO difiere mucho.
        alerta_nombres: !!rev.conflicto,
        // El nombre que publica la cadena que gana en precio. Es el que hay
        // que mostrar: el nombre global del EAN puede ser el de otra cadena
        // (caso Silisur: "Shampoo Lava Coche" de Jumbo con el precio de
        // Carrefour, que en realidad es "Lava autos con silicona").
        nombre_ganador: rev.ganador ? rev.ganador.nombre : null,
        store_ganador: rev.ganador ? rev.ganador.store : null,
      };
    }),
  });
});

// ---------------- CARRITO Y AHORRO ----------------
// El usuario arma una "compra": los productos que compró y en qué super.
// Con eso se calcula cuánto ahorró frente al super más caro, y se acumula por
// rango de fechas igual que la variacion de precios.
db.exec(`
  CREATE TABLE IF NOT EXISTS cart_purchases (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    store_id   TEXT NOT NULL,
    fecha      TEXT NOT NULL,
    total      REAL NOT NULL DEFAULT 0,
    ahorro     REAL NOT NULL DEFAULT 0,
    creado_en  TEXT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS cart_items (
    purchase_id INTEGER NOT NULL,
    ean         TEXT NOT NULL,
    nombre      TEXT,
    cantidad    REAL NOT NULL DEFAULT 1,
    precio      REAL,
    precio_alterno REAL,
    verificado  TEXT,
    motivo      TEXT,
    PRIMARY KEY (purchase_id, ean)
  );
  CREATE INDEX IF NOT EXISTS idx_cart_user ON cart_purchases(user_id, fecha);
`);

// El campo `discount` viene como texto: "-10%", "-25%", "2x1"...
// Devuelve el descuento como fraccion (0.10). Lo que no se entiende, no suma.
function fraccionDescuento(texto) {
  if (!texto) return 0;
  const m = String(texto).match(/(\d+(?:[.,]\d+)?)\s*%/);
  if (!m) return 0;
  const n = parseFloat(m[1].replace(',', '.'));
  if (!isFinite(n) || n <= 0 || n > 100) return 0;
  return n / 100;
}

// Cuánto cuesta el carrito en cada super, y cuánto se ahorra en cada uno por
// descuentos propios (un 2x1 o un -25% cuenta aunque no haya otro super).
function costoPorSuper(items) {
  const totals = {};
  const descuentos = {};
  const supers = SUPERS().map(s => s.id);
  for (const sid of supers) {
    let suma = 0;
    let desc = 0;
    let completo = true;
    for (const it of items) {
      const fila = db.prepare(
        'SELECT price, discount FROM store_prices WHERE ean = ? AND store_id = ? AND price IS NOT NULL'
      ).get(it.ean, sid);
      if (!fila) { completo = false; break; }
      const cant = it.cantidad || 1;
      const base = fila.price * cant;
      const pct = fraccionDescuento(fila.discount);
      suma += base * (1 - pct);
      desc += base * pct;
    }
    if (completo) { totals[sid] = suma; descuentos[sid] = desc; }
  }
  return { totals, descuentos };
}

// Ahorro del carrito, siempre contra los precios de HOY (sin historico):
//   1. Diferencia entre el super mas caro y el mas barato, entre los que tienen
//      TODOS los productos del carrito.
//   2. Mas lo que cada producto ahorra por su propio descuento.
function calcularAhorro(items) {
  const { totals, descuentos } = costoPorSuper(items);
  const valores = Object.values(totals);
  const sup = valores.length >= 2 ? Math.max(...valores) - Math.min(...valores) : 0;
  const porDescuento = Object.values(descuentos).reduce((a, b) => a + b, 0);
  // El descuento del super elegido no se suma dos veces: si el super mas
  // barato es el que descuenta, ya esta incluido en la diferencia.
  const ahorro = Math.round((sup + (valores.length >= 2 ? 0 : porDescuento)) * 100) / 100;

  // Referencia para el porcentaje: lo que costaria sin descuentos en el super
  // mas caro que tenga el carrito completo (o, si hay uno solo, en ese).
  const referencia = valores.length ? Math.max(...valores) : 0;
  const pct = referencia > 0 ? (ahorro / referencia) * 100 : 0;

  return {
    totals,
    descuentos,
    ahorro,
    ahorro_pct: Math.round(pct * 10) / 10,
    referencia: Math.round(referencia * 100) / 100,
  };
}

// Caida de un producto: precio de hoy contra el maximo de los ultimos N dias,
// solo con los supers indicados. Devuelve una fraccion (0.25 = cayo 25%).
function caidaDe(ean, dias, supers) {
  const lista = supers && supers.length ? supers : null;
  const filtro = lista ? `AND ph.store_id IN (${lista.map(() => '?').join(',')})` : '';
  const r = db.prepare(`
    SELECT MAX(ph.price) AS maxp FROM price_history ph
    WHERE ph.ean = ? AND ph.available = 1 AND ph.price IS NOT NULL
      AND ph.date >= date('now', '-' || ? || ' days') ${filtro}
  `).get(ean, dias, ...(lista || []));
  if (!r || !r.maxp) return 0;
  const hoy = db.prepare(`
    SELECT MIN(price) AS p FROM store_prices
    WHERE ean = ? AND available = 1 AND price IS NOT NULL
  `).get(ean);
  if (!hoy || !hoy.p || hoy.p <= 0 || r.maxp <= hoy.p) return 0;
  return 1 - (hoy.p / r.maxp);
}

app.post('/api/cart/calcular', (req, res) => {
  const items = Array.isArray(req.body.items) ? req.body.items : [];
  if (!items.length) return res.json({ totals: {}, ahorro: 0, ahorro_pct: 0, descuentos: {} });
  const r = calcularAhorro(items);
  const conPrecios = preciosDe(items.map(i => String(i.ean)));

  // Variaciones: solo si la persona las pidio expresamente.
  let ahorroVar = 0;
  const variaciones = {};
  if (req.body.incluir_variaciones) {
    const dias = Math.max(1, Math.min(365, parseInt(req.body.dias) || 30));
    const supers = Array.isArray(req.body.supers) && req.body.supers.length ? req.body.supers : null;
    for (const it of items) {
      const c = caidaDe(String(it.ean), dias, supers);
      if (!c) continue;
      const precios = conPrecios[it.ean] || {};
      const precio = Object.values(precios)[0]?.price || 0;
      const monto = precio * (it.cantidad || 1) * c;
      ahorroVar += monto;
      variaciones[it.ean] = { caida: c, monto };
    }
  }

  res.json({
    ...r,
    prices: conPrecios,
    ahorro_variaciones: Math.round(ahorroVar * 100) / 100,
    variaciones,
  });
});

app.get('/api/cart/summary', requireUser, (req, res) => {
  const desde = (req.query.desde || '1970-01-01').slice(0, 10);
  const hasta = (req.query.hasta || '9999-12-31').slice(0, 10);
  const filas = db.prepare(`
    SELECT fecha, SUM(ahorro) ahorro, SUM(total) total, COUNT(*) compras
    FROM cart_purchases
    WHERE user_id = ? AND fecha BETWEEN ? AND ?
    GROUP BY fecha ORDER BY fecha ASC
  `).all(req.user.id, desde, hasta);
  const total = filas.reduce((a, f) => a + (f.ahorro || 0), 0);
  res.json({ serie: filas, ahorro_total: total });
});

app.get('/api/cart', requireUser, (req, res) => {
  const compras = db.prepare(`
    SELECT * FROM cart_purchases WHERE user_id = ? ORDER BY fecha DESC, id DESC LIMIT 50
  `).all(req.user.id);
  for (const c of compras) {
    c.items = db.prepare('SELECT * FROM cart_items WHERE purchase_id = ?').all(c.id);
  }
  res.json(compras);
});

app.post('/api/cart', requireUser, (req, res) => {
  const { store_id, items, fecha } = req.body;
  if (!Array.isArray(items) || !items.length) {
    return res.status(400).json({ error: 'El carrito esta vacio' });
  }
  const store = db.prepare('SELECT id FROM stores WHERE id = ?').get(String(store_id || ''));
  if (!store) return res.status(400).json({ error: 'Supermercado desconocido' });

  try {
    const calc = calcularAhorro(items);
    const ahorro = calc.ahorro;
    const total = Math.round(items.reduce((a, it) => a + ((it.precio || 0) * (it.cantidad || 1)), 0) * 100) / 100;
    const dia = (fecha || now().split('T')[0]).slice(0, 10);

    const info = db.prepare(`
      INSERT INTO cart_purchases (user_id, store_id, fecha, total, ahorro, creado_en)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run(req.user.id, store.id, dia, total, ahorro, now());

    const insItem = db.prepare(`
      INSERT INTO cart_items (purchase_id, ean, nombre, cantidad, precio, precio_alterno, verificado, motivo)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `);
    for (const it of items) {
      insItem.run(info.lastInsertRowid, String(it.ean), it.nombre || null,
        it.cantidad || 1, it.precio ?? null, it.precio_alterno ?? null,
        it.verificado ?? null, it.motivo ?? null);
    }

    // La verificacion del carrito alimenta el sistema de reportes que ya existe:
    // un producto marcado "incorrecto" queda registrado como un problema real.
    const insReport = db.prepare(`
      INSERT INTO reports (ean, name, reason, details, created_at, user_id, username)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `);
    for (const it of items) {
      if (it.verificado !== 'incorrecto') continue;
      insReport.run(String(it.ean), it.nombre || '', it.motivo || 'Verificación en carrito',
        `Marcado al verificar una compra en ${store.id}`, now(), req.user.id, req.user.username);
    }

    res.json({ success: true, ahorro, ahorro_pct: calc.ahorro_pct, total, totals: calc.totals });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

app.delete('/api/cart/:id', requireUser, (req, res) => {
  const id = parseInt(req.params.id);
  const dueno = db.prepare('SELECT user_id FROM cart_purchases WHERE id = ?').get(id);
  if (!dueno || dueno.user_id !== req.user.id) {
    return res.status(404).json({ error: 'Compra no encontrada' });
  }
  db.prepare('DELETE FROM cart_items WHERE purchase_id = ?').run(id);
  db.prepare('DELETE FROM cart_purchases WHERE id = ?').run(id);
  res.json({ success: true });
});

const port = process.env.PORT || 3000;
app.listen(port, () => console.log(`\n🚀 MarketMax corriendo en http://localhost:${port}\n`));