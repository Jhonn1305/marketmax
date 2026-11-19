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
    SELECT w.ean, w.list_name, w.note, w.created_at,
           p.name, p.brand, p.vea_price, p.vea_link, p.vea_available, p.vea_discount,
           p.coto_price, p.coto_link, p.coto_available
    FROM watchlist w
    LEFT JOIN products p ON p.ean = w.ean
    WHERE w.user_id = ?
    ORDER BY w.created_at DESC
  `).all(req.user.id);
  res.json(rows);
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
app.get('/api/stats', (req, res) => {
  const total = db.prepare('SELECT COUNT(*) c FROM products').get().c;
  const comp = db.prepare('SELECT COUNT(*) c FROM products WHERE vea_price IS NOT NULL AND coto_price IS NOT NULL').get().c;
  const upd = db.prepare('SELECT MAX(updated_at) u FROM products').get().u;
  res.json({ total, comparables: comp, updated_at: upd });
});

app.get('/api/health', (req, res) => {
  const totalVea = db.prepare('SELECT COUNT(*) c FROM products WHERE vea_available = 1').get().c;
  const totalCoto = db.prepare('SELECT COUNT(*) c FROM products WHERE coto_available = 1').get().c;
  res.json({ 
    vea: { status: totalVea > 1000 ? 'ok' : (totalVea > 0 ? 'warning' : 'error'), total: totalVea }, 
    coto: { status: totalCoto > 1000 ? 'ok' : (totalCoto > 0 ? 'warning' : 'error'), total: totalCoto } 
  });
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

app.get('/api/history/:ean', (req, res) => {
  const history = db.prepare(`SELECT date, vea_price, coto_price FROM price_history WHERE ean = ? ORDER BY date ASC`).all(req.params.ean);
  res.json(history);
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
  
  try {
    const exists = db.prepare('SELECT ean FROM products WHERE ean = ?').get(finalEan);
    if (exists) {
      const col = supermarket === 'vea' ? 'vea_price' : 'coto_price';
      db.prepare(`UPDATE products SET ${col} = ?, updated_at = ? WHERE ean = ?`).run(price, now(), finalEan);
    } else {
      const col = supermarket === 'vea' ? 'vea_price' : 'coto_price';
      const availCol = supermarket === 'vea' ? 'vea_available' : 'coto_available';
      db.prepare(`INSERT INTO products (ean, name, brand, ${col}, ${availCol}, updated_at) VALUES (?, ?, ?, ?, 1, ?)`).run(finalEan, name, brand, price, now());
    }
    
    // Historial
    const today = now().split('T')[0];
    const hExists = db.prepare('SELECT 1 FROM price_history WHERE ean = ? AND date = ?').get(finalEan, today);
    if (!hExists) {
      const vPrice = supermarket === 'vea' ? price : null;
      const cPrice = supermarket === 'coto' ? price : null;
      const vAvail = supermarket === 'vea' ? 1 : 0;
      const cAvail = supermarket === 'coto' ? 1 : 0;
      db.prepare('INSERT INTO price_history (ean, date, vea_price, coto_price, vea_available, coto_available) VALUES (?, ?, ?, ?, ?, ?)').run(finalEan, today, vPrice, cPrice, vAvail, cAvail);
    }
    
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
  const eans = req.query.eans ? req.query.eans.split(',') : null;
  const limit = Math.min(parseInt(req.query.limit) || 50, 200);
  const offset = parseInt(req.query.offset) || 0;

  // 🔥 Si viene una lista de EANs (Watchlist), los buscamos a todos sin límite
  if (eans && eans.length > 0) {
    const placeholders = eans.map(() => '?').join(',');
    const rows = db.prepare(`
      SELECT ean, name, brand, cats, vea_price, vea_unit_price, vea_link, vea_available, 
             coto_price, coto_unit_price, coto_link, coto_available, quarantine_reason, updated_at, vea_discount
      FROM products WHERE ean IN (${placeholders})
    `).all(eans);
    return res.json({ total: rows.length, rows });
  }

  const where = ['(vea_price IS NOT NULL OR coto_price IS NOT NULL)'];
  
  if (audit) {
    where.push('quarantine = 1');
  } else {
    where.push('quarantine = 0');
    where.push('(vea_available = 1 OR coto_available = 1)');
  }

  const params = { limit, offset };
  
  if (winner === 'vea') where.push('vea_available = 1 AND coto_available = 1 AND vea_price < coto_price');
  if (winner === 'coto') where.push('vea_available = 1 AND coto_available = 1 AND coto_price < vea_price');
  if (winner === 'tie') where.push('vea_available = 1 AND coto_available = 1 AND vea_price = coto_price');
  
  if (q) { where.push('(name LIKE @q OR brand LIKE @q)'); params.q = `%${q}%`; }
  if (cat) { where.push('cats LIKE @cat'); params.cat = `%${cat}%`; }

  const whereSql = 'WHERE ' + where.join(' AND ');
  const total = db.prepare(`SELECT COUNT(*) c FROM products ${whereSql}`).get(params).c;
  
  const rows = db.prepare(`
    SELECT ean, name, brand, cats, 
           vea_price, vea_unit_price, vea_link, vea_available, 
           coto_price, coto_unit_price, coto_link, coto_available, 
           quarantine_reason, updated_at, vea_discount
    FROM products ${whereSql}
    ORDER BY 
      CASE 
        WHEN vea_price IS NOT NULL AND coto_price IS NOT NULL 
        THEN ABS(coto_price - vea_price) * 1.0 / MAX(vea_price, coto_price) 
        ELSE -1 
      END DESC
    LIMIT @limit OFFSET @offset
  `).all(params);
  
  res.json({ total, rows });
});

const port = process.env.PORT || 3000;
app.listen(port, () => console.log(`\n🚀 MarketMax corriendo en http://localhost:${port}\n`));
