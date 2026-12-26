const express = require('express');
const Database = require('better-sqlite3');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');

const DEFAULT_DB = path.join(__dirname, '..', 'db', 'marketmax.db');
const DB_PATH = path.resolve(process.env.MARKETMAX_DB || DEFAULT_DB);
const LOGS_DIR = path.join(__dirname, '..', 'logs');

// Sucursales por localidad. Es un archivo del repo (no de la base): cambia poco
// y lo arma tests/revision/armar_sucursales_json.py desde lo que cada super
// expone. Se lee una vez al arrancar; si no esta, las rutas responden 404 y la
// pagina simplemente no muestra el selector.
const SUCURSALES_PATH = path.join(__dirname, '..', 'sucursales.json');
let sucursalesCache = null;
function leerSucursales() {
  if (sucursalesCache) return sucursalesCache;
  try {
    return (sucursalesCache = JSON.parse(fs.readFileSync(SUCURSALES_PATH, 'utf8')));
  } catch (e) {
    return null;
  }
}

if (!fs.existsSync(LOGS_DIR)) fs.mkdirSync(LOGS_DIR);

// config.txt de ESTA PC (no va al repo): TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, etc.
// Mismo formato que lee utils/enviar_telegram.py. El servidor lo usa para la
// prueba de Telegram (seccion 68) cuando faltan las variables de entorno.
function leerConfigTxt() {
  const out = {};
  try {
    const f = path.join(__dirname, '..', 'config.txt');
    if (!fs.existsSync(f)) return out;
    for (const linea of fs.readFileSync(f, 'utf8').split(/\r?\n/)) {
      const l = linea.trim();
      if (!l || l.startsWith('#') || !l.includes('=')) continue;
      const i = l.indexOf('=');
      out[l.slice(0, i).trim()] = l.slice(i + 1).trim();
    }
  } catch (e) { /* sin config */ }
  return out;
}

let db;
try {
  db = new Database(DB_PATH, { readonly: false, fileMustExist: true });
  db.exec(`
    CREATE TABLE IF NOT EXISTS reports (
      id INTEGER PRIMARY KEY AUTOINCREMENT, ean TEXT, name TEXT, reason TEXT, details TEXT, created_at TEXT
    );
    -- Productos manuales (paso 7). El precio vive en products + store_prices
    -- como cualquier otro; esta tabla es la que dice QUIEN lo cargo y le avisa a
    -- load.py que no lo borre en la proxima actualizacion.
    -- La tabla vieja custom_products se creaba aca pero ningun endpoint la uso
    -- nunca (0 filas desde el principio): la reemplaza esta.
    CREATE TABLE IF NOT EXISTS manual_products (
      ean        TEXT NOT NULL,
      store_id   TEXT NOT NULL,
      owner_id   INTEGER NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      -- paso 8: si el precio es de un producto del CATALOGO (elegido en el
      -- buscador), aca va su EAN. Si es NULL, es un producto inventado.
      producto_ean TEXT,
      PRIMARY KEY (ean, store_id, owner_id)
    );
    CREATE INDEX IF NOT EXISTS idx_manual_ean   ON manual_products(ean);
    CREATE INDEX IF NOT EXISTS idx_manual_owner ON manual_products(owner_id);

    -- LOCALES PROPIOS (paso 8): una dietetica, la feria, un chino. No son uno
    -- de los 5 supers. La tabla stores guarda la lista GLOBAL que arma las
    -- columnas de la comparacion (con id 'loc_...'), y esta tabla dice de quien
    -- es cada uno y si el dueño lo quiere ver ahi. Borrar el local NO borra la
    -- fila de stores: locations manda.
    CREATE TABLE IF NOT EXISTS locations (
      id         TEXT PRIMARY KEY,
      owner_id   INTEGER NOT NULL,
      nombre     TEXT NOT NULL,
      color      TEXT,
      en_compra  INTEGER NOT NULL DEFAULT 1,
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_locations_owner ON locations(owner_id);

    -- Los 3 switches de "Gestionar > Configurar". Ocultar no borra nada.
    CREATE TABLE IF NOT EXISTS manual_config (
      owner_id         INTEGER PRIMARY KEY,
      en_rankings      INTEGER NOT NULL DEFAULT 1,
      en_comparaciones INTEGER NOT NULL DEFAULT 1,
      ocultos          INTEGER NOT NULL DEFAULT 0,
      updated_at       TEXT NOT NULL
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

    -- Campanita de alertas: por producto, no por "falta". Ver /api/alertas.
    CREATE TABLE IF NOT EXISTS notificaciones (
      user_id      INTEGER NOT NULL,
      ean          TEXT NOT NULL,
      activo       INTEGER NOT NULL DEFAULT 1,
      umbral_pct   REAL NOT NULL DEFAULT 5,
      dias_freno   INTEGER NOT NULL DEFAULT 7,
      ultimo_aviso TEXT,
      creado_en    TEXT NOT NULL,
      PRIMARY KEY (user_id, ean)
    );
    CREATE TABLE IF NOT EXISTS alertas_pendientes (
      user_id      INTEGER NOT NULL,
      ean          TEXT NOT NULL,
      motivo       TEXT NOT NULL,
      store_id     TEXT NOT NULL,
      precio       REAL,
      precio_antes REAL,
      pct          REAL,
      etiqueta     TEXT,
      updated_at   TEXT NOT NULL,
      PRIMARY KEY (user_id, ean, store_id)
    );
    -- Lo que YA se aviso: es lo que hace que el freno funcione.
    CREATE TABLE IF NOT EXISTS alertas_enviadas (
      id       INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id  INTEGER NOT NULL,
      ean      TEXT NOT NULL,
      store_id TEXT NOT NULL,
      precio   REAL,
      agua_en  TEXT NOT NULL
    );
    CREATE UNIQUE INDEX IF NOT EXISTS idx_alertas_enviadas_unico
      ON alertas_enviadas(user_id, ean, store_id, agua_en);

    -- Chats de Telegram que reciben avisos (seccion 70). Un chat puede ser un
    -- grupo o un privado; puede estar asociado a un usuario o ser el chat
    -- general (user_id NULL). "tipo" es lo que informa Telegram: group,
    -- supergroup o private.
    CREATE TABLE IF NOT EXISTS telegram_chats (
      chat_id    TEXT PRIMARY KEY,
      user_id    INTEGER,
      tipo       TEXT,
      titulo     TEXT,
      creado_en  TEXT NOT NULL
    );

    -- Grupos familiares: comparten supermercados y precios manuales.
    CREATE TABLE IF NOT EXISTS grupos (
      id         INTEGER PRIMARY KEY AUTOINCREMENT,
      nombre     TEXT NOT NULL,
      creado_en  TEXT NOT NULL
    );
    -- Invitaciones: se guarda el HASH, nunca el codigo en claro.
    CREATE TABLE IF NOT EXISTS grupo_invitaciones (
      codigo_hash TEXT PRIMARY KEY,
      grupo_id    INTEGER NOT NULL,
      creado_por  INTEGER NOT NULL,
      creado_en   TEXT NOT NULL,
      expires_at  TEXT NOT NULL,
      usado_por   INTEGER,
      usado_en    TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_grupo_inv_grupo ON grupo_invitaciones(grupo_id);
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

  // Migracion: grupo familiar del usuario (ver /api/grupo). NULL = sin grupo.
  const ucols = db.prepare('PRAGMA table_info(users)').all().map(c => c.name);
  if (!ucols.includes('grupo_id')) {
    db.exec('ALTER TABLE users ADD COLUMN grupo_id INTEGER');
  }
  db.exec('CREATE INDEX IF NOT EXISTS idx_users_grupo ON users(grupo_id)');

  // Migracion paso 8: en una base que ya existia, CREATE TABLE IF NOT EXISTS no
  // agrega `producto_ean` a manual_products. Sin esto, todo INSERT con la
  // columna nueva fallaria en la PC (que ya tiene la tabla de antes).
  const mcols = db.prepare('PRAGMA table_info(manual_products)').all().map(c => c.name);
  if (!mcols.includes('producto_ean')) {
    db.exec('ALTER TABLE manual_products ADD COLUMN producto_ean TEXT');
  }
} catch (err) {
  console.error(`No se pudo abrir ${DB_PATH}: ${err.message}`);
  process.exit(1);
}

// La base de la PC (vieja) tiene imagen solo en el catalogo JSON y calcula
// caidas desde price_history. La nueva DB local de Electron trae image_url y
// product_caidas precalculadas. El mismo server sirve para las dos.
const PRODUCT_COLS = db.prepare('PRAGMA table_info(products)').all().map(c => c.name);
const HAS_IMAGE_URL = PRODUCT_COLS.includes('image_url');
const HAS_CATS_ROOT = PRODUCT_COLS.includes('cats_root');
const HAS_PRODUCT_CAIDAS = !!db.prepare(
  "SELECT 1 x FROM sqlite_master WHERE type='table' AND name='product_caidas'"
).get();
const HAS_ACTUALIZACION = !!db.prepare(
  "SELECT 1 x FROM sqlite_master WHERE type='table' AND name='actualizacion'"
).get();
const HAS_FTS = !!db.prepare(
  "SELECT 1 x FROM sqlite_master WHERE type='table' AND name='products_fts'"
).get();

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

// Para lo que se puede ver sin cuenta pero cambia si la hay (los locales
// propios). Nunca corta el pedido: si no hay sesion, sigue sin usuario.
function usuarioOpcional(req, res, next) {
  req.user = userFromRequest(req);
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

// ---------------- GRUPOS FAMILIARES ----------------
// Para que sirven: los supermercados y precios cargados a mano son de la CASA,
// no de la persona. Si la carniceria la carga uno, la tiene que ver el otro.
//
// Lo que NO cambia: la campanita de alertas y los favoritos siguen siendo por
// usuario. Cada uno monitorea lo que le interesa.
//
// Se entra por invitacion, igual que el acceso por codigo de /api/acceso:
// alguien del grupo genera un codigo, el otro lo pega y queda adentro.
// El codigo se guarda HASHEADO (sha256), y en claro se muestra UNA sola vez.
//
// Detalle que importa: no se guarda "grupo_id" en la sesion ni en la tabla
// users. Se busca en cada request (grupoDeUsuario), asi una persona que
// cambia de grupo cambia al instante y no hay dato duplicado que se
// desincronice.

function grupoDeUsuario(userId) {
  if (userId == null) return null;
  const f = db.prepare('SELECT grupo_id FROM users WHERE id = ?').get(userId);
  return f && f.grupo_id != null ? f.grupo_id : null;
}

// Grupo del usuario que hace el pedido. `req.user` lo pone requireUser.
function grupoDe(req) {
  return grupoDeUsuario(req.user.id);
}

// Hace que TODOS los miembros del grupo compartan el grupo del que invita.
function unirAlGrupo(userId, grupoId) {
  db.transaction(() => {
    db.prepare('UPDATE users SET grupo_id = ? WHERE id = ?').run(grupoId, userId);
    db.prepare('UPDATE users SET grupo_id = ? WHERE grupo_id = ? AND id != ?')
      .run(grupoId, grupoId, userId);
  })();
  cacheAlertas.clave = '';
}

// Crea un grupo nuevo con el usuario como unico miembro.
app.post('/api/grupo', requireUser, (req, res) => {
  const nombre = String(req.body.nombre || 'Mi familia').trim().slice(0, 40) || 'Mi familia';
  if (grupoDe(req)) {
    return res.status(409).json({ error: 'Ya estás en un grupo' });
  }
  const info = db.prepare('INSERT INTO grupos (nombre, creado_en) VALUES (?, ?)').run(nombre, now());
  db.prepare('UPDATE users SET grupo_id = ? WHERE id = ?').run(info.lastInsertRowid, req.user.id);
  res.json({ grupo_id: info.lastInsertRowid, nombre, miembros: 1 });
});

app.get('/api/grupo', requireUser, (req, res) => {
  const gid = grupoDe(req);
  if (!gid) return res.json({ grupo: null, miembros: [], invitaciones: [] });
  const g = db.prepare('SELECT id, nombre, creado_en FROM grupos WHERE id = ?').get(gid);
  const miembros = db.prepare('SELECT id, username FROM users WHERE grupo_id = ? ORDER BY username')
    .all(gid);
  const invitaciones = db.prepare(`
    SELECT codigo_hash, expires_at, creado_en, usado_por
    FROM grupo_invitaciones WHERE grupo_id = ? ORDER BY creado_en DESC LIMIT 10
  `).all(gid).map(i => ({
    vence: i.expires_at,
    usado: i.usado_por != null,
    usada_por: i.usado_por,
  }));
  res.json({ grupo: g, miembros, invitaciones });
});

// Genera un codigo de invitacion. Devuelve el codigo EN CLARO una sola vez:
// despues solo existe el hash y no se puede recuperar.
app.post('/api/grupo/invitar', requireUser, (req, res) => {
  const gid = grupoDe(req);
  if (!gid) return res.status(400).json({ error: 'Primero creá un grupo' });
  const codigo = crypto.randomBytes(9).toString('base64url');
  const hash = crypto.createHash('sha256').update(codigo).digest('hex');
  const vence = new Date(Date.now() + 7 * 86400000).toISOString();
  db.prepare(`
    INSERT INTO grupo_invitaciones (grupo_id, codigo_hash, creado_por, creado_en, expires_at)
    VALUES (?, ?, ?, ?, ?)
  `).run(gid, hash, req.user.id, now(), vence);
  res.json({ codigo, vence, mostrar_una_vez: true });
});

// Canjea una invitacion: el usuario entra al grupo de quien invito.
app.post('/api/grupo/unirse', requireUser, (req, res) => {
  const codigo = String(req.body.codigo || '').trim();
  if (!codigo) return res.status(400).json({ error: 'Falta el código' });
  const hash = crypto.createHash('sha256').update(codigo).digest('hex');
  const inv = db.prepare('SELECT * FROM grupo_invitaciones WHERE codigo_hash = ?').get(hash);
  // Mismo mensaje para "no existe", "vencido" y "ya usado": no se filtra cual.
  if (!inv || inv.usado_por != null || inv.expires_at < new Date().toISOString()) {
    return res.status(401).json({ error: 'Invitación inválida o vencida' });
  }
  db.prepare('UPDATE grupo_invitaciones SET usado_por = ?, usado_en = ? WHERE codigo_hash = ?')
    .run(req.user.id, now(), hash);
  // Si ya estaba en OTRO grupo, se fusiona: no se cubican grupos.
  const anterior = grupoDe(req);
  unirAlGrupo(req.user.id, inv.grupo_id);
  if (anterior && anterior !== inv.grupo_id) {
    db.prepare('UPDATE users SET grupo_id = ? WHERE grupo_id = ?').run(inv.grupo_id, anterior);
    db.prepare('DELETE FROM grupos WHERE id = ?').run(anterior);
  }
  const g = db.prepare('SELECT id, nombre FROM grupos WHERE id = ?').get(inv.grupo_id);
  res.json({ grupo: g });
});

// Salir del grupo. No borra nada mas: el inventario manual es del grupo.
app.post('/api/grupo/salir', requireUser, (req, res) => {
  db.prepare('UPDATE users SET grupo_id = NULL WHERE id = ?').run(req.user.id);
  res.json({ success: true });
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
  // OJO: el secreto es `secrets.token_urlsafe(24)`, que PUEDE tener "-".
  // Por eso se parte por el PRIMER guion (el que separa usuario y secreto) y
  // no por el ultimo: con `lastIndexOf` el codigo de raderlycampos (secreto
  // "MWgV1iI5P5-p5l...") daba usuario "raderlycampos-MWgV1iI5P5" -> no
  // existia -> auto-login y subida de alertas fallaban. Medido el 16/12.
  const i = codigo.indexOf('-');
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

// ---------------- ALERTAS DE PRECIO (campanita) ----------------
// Que avisa: SOLO los productos que el usuario puso en la campanita.
// NO hay inventario ni "me falta": se asume que si lo estas monitoreando es
// porque te interesa comprarlo. Esa decision de producto esta en
// ESTADO_DEL_PROYECTO.md, seccion "alertas".
//
// Cuando avisa, dos motivos independientes:
//   1. baja   : el mejor precio disponible cayo al menos umbral_pct% contra el
//               precio ANTERIOR DEL MISMO SUPER (no contra otro super, eso
//               seria una diferencia entre cadenas, no una oferta).
//   2. promo  : el super tiene una promo activa (descuento directo o
//               condicional tipo 3x2/2da). Las condicionales se avisan igual
//               pero con la etiqueta bien puesta, para no mentir el precio.
//
// Freno: dias_freno por producto. Sin esto, un producto con promo permanente
// te manda un mensaje por dia y a la semana silencias el bot.

const ALERTA_DIAS_FRENO = 7;
const ALERTA_UMBRAL_PCT = 5;

// Fecha de la ultima foto de la base.
//
// OJO: NO se usa `updated_at`. Esa columna es UTC (22:40 del 7 = 19:40 del 7
// en Mendoza, pero a las 00:40 del 8 ya es el 8), mientras que `price_history`
// la escribe `load.py` con date('now'), que en SQLite tambien es UTC pero
// normalizada a YYYY-MM-DD. Si las dos no coinciden, el freno de alertas y la
// comparacion contra la foto anterior se corren un dia. Por eso todo se
// pregunta a `price_history`, que es la tabla de la que se leen los precios
// historicos igual.
function fechaFoto() {
  const r = db.prepare('SELECT MAX(date) d FROM price_history').get();
  return r ? r.d : null;
}

// Fecha de la foto ANTERIOR a `hoy` en el historial.
function fechaFotoAnterior(hoy) {
  const r = db.prepare(
    'SELECT MAX(date) d FROM price_history WHERE date < ?'
  ).get(hoy);
  return r ? r.d : null;
}

function esDiaDeAgua(hoy) {
  const r = db.prepare(
    'SELECT 1 x FROM price_history WHERE date = ? LIMIT 1'
  ).get(hoy);
  return !!r;
}

// Precio que se le queda al cliente: el mejor (menor) entre los supers con
// stock. `price` ya viene final, nunca se le resta el descuento otra vez.
const SQL_MEJOR = `
  SELECT sp.ean, sp.store_id, sp.price, sp.discount
  FROM store_prices sp
  JOIN (SELECT ean, MIN(price) mn FROM store_prices
        WHERE available = 1 AND price > 0 GROUP BY ean) m
    ON m.ean = sp.ean AND m.mn = sp.price
  WHERE sp.available = 1 AND sp.price > 0
`;

/**
 * Recalcula el "que avisaria hoy" de un usuario y lo deja en
 * alertas_pendientes. Se cachea por sello de la base: la base cambia una vez
 * por dia, no hace falta recalcular en cada request.
 */
let cacheAlertas = { clave: '', hasta: 0, filas: [] };

function calcularAlertas(userId, { forzar = false } = {}) {
  const clave = `${userId}:${selloDeLaBase()}`;
  const ahora = Date.now();
  if (!forzar && cacheAlertas.clave === clave && ahora < cacheAlertas.hasta) {
    return cacheAlertas.filas;
  }

  const vigentes = db.prepare(`
    SELECT n.ean, n.umbral_pct, n.dias_freno, n.ultimo_aviso,
           p.name, p.brand
    FROM notificaciones n
    LEFT JOIN products p ON p.ean = n.ean
    WHERE n.user_id = ? AND n.activo = 1
  `).all(userId);

  if (!vigentes.length) {
    cacheAlertas = { clave, hasta: ahora + 60000, filas: [] };
    return [];
  }

  const hoy = fechaFoto() || new Date().toISOString().slice(0, 10);
  const ayer = fechaFotoAnterior(hoy);
  const hayAgua = esDiaDeAgua(hoy);

  const eans = vigentes.map(v => v.ean);
  const ph = eans.map(() => '?').join(',');

  // Mejor precio de hoy por producto.
  const mejores = db.prepare(`${SQL_MEJOR} AND sp.ean IN (${ph})`).all(...eans);
  const porEan = new Map();
  for (const m of mejores) {
    if (!porEan.has(m.ean)) porEan.set(m.ean, m);
  }

  // Precio del MISMO super en la foto anterior.
  const ant = new Map();
  if (ayer) {
    const filas = db.prepare(`
      SELECT ean, store_id, price FROM price_history
      WHERE date = ? AND ean IN (${ph}) AND available = 1 AND price > 0
    `).all(ayer, ...eans);
    for (const f of filas) ant.set(`${f.ean}|${f.store_id}`, f.price);
  }

  const filas = [];
  for (const v of vigentes) {
    const m = porEan.get(v.ean);
    if (!m) continue;

    // Freno: si ya se aviso hace menos de dias_freno, no se repite.
    if (!forzar && v.ultimo_aviso) {
      const dias = (Date.now() - new Date(v.ultimo_aviso).getTime()) / 86400000;
      if (dias < (v.dias_freno || ALERTA_DIAS_FRENO)) continue;
    }

    const antes = ant.get(`${v.ean}|${m.store_id}`);
    const umbral = v.umbral_pct != null ? v.umbral_pct : ALERTA_UMBRAL_PCT;
    let pct = null;
    if (antes && antes > 0) pct = (1 - m.price / antes) * 100;

    const tipo = tipoDescuento(m.discount);
    const hayBaja = pct != null && pct >= umbral;
    const hayPromo = tipo != null;

    if (!hayBaja && !hayPromo) continue;

    filas.push({
      user_id: userId,
      ean: v.ean,
      // Si ademas de promo bajo, el motivo que importa es la baja.
      motivo: hayBaja ? 'baja' : 'promo',
      store_id: m.store_id,
      precio: m.price,
      precio_antes: antes != null ? antes : null,
      pct: pct != null ? Math.round(pct * 10) / 10 : null,
      etiqueta: m.discount || null,
      tipo_promo: tipo,
      // Un dia sin foto en el historial invalida la comparacion: se dice, no
      // se inventa un 0.
      comparacion_vieja: !hayAgua || !antes,
      nombre: v.name || null,
      marca: v.brand || null,
    });
  }

  const guardar = db.transaction(() => {
    db.prepare('DELETE FROM alertas_pendientes WHERE user_id = ?').run(userId);
    const ins = db.prepare(`
      INSERT OR REPLACE INTO alertas_pendientes
        (user_id, ean, motivo, store_id, precio, precio_antes, pct, etiqueta, updated_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);
    const ts = new Date().toISOString();
    for (const f of filas) {
      ins.run(f.user_id, f.ean, f.motivo, f.store_id, f.precio,
              f.precio_antes, f.pct, f.etiqueta, ts);
    }
  });
  guardar();

  cacheAlertas = { clave, hasta: ahora + 60000, filas };
  return filas;
}

// Devuelve el "que avisaria hoy" y se lo MIRA en pantalla. No manda nada a
// nadie: mandar es el Nivel 3 (Telegram) y todavia no existe.
app.get('/api/alertas/pendientes', requireUser, (req, res) => {
  const forzar = req.query.forzar === '1';
  const filas = calcularAlertas(req.user.id, { forzar });
  const hoy = fechaFoto();
  const ayer = hoy ? fechaFotoAnterior(hoy) : null;
  res.json({
    total: filas.length,
    dia: hoy,
    // Dias de historial sin foto entre la de ayer y hoy. Si es > 0, las
    // comparaciones de "baja" se hacen contra una foto vieja y el cron tiene
    // que decirlo en vez de mandar una alerta que puede ser falsa.
    dias_sin_foto: diasSinFoto(hoy, ayer),
    foto_anterior: ayer,
    // Se manda todo de una: es una sola notificacion con varios productos.
    items: filas,
  });
});

// Cuantos dias de calendario faltan entre dos fotos del historial.
// 2026-12-05 -> 2026-12-07 = 1 dia sin foto (el 6).
function diasSinFoto(hoy, ayer) {
  if (!hoy || !ayer) return null;
  const a = Date.parse(ayer + 'T00:00:00Z');
  const b = Date.parse(hoy + 'T00:00:00Z');
  if (!Number.isFinite(a) || !Number.isFinite(b)) return null;
  return Math.max(0, Math.round((b - a) / 86400000) - 1);
}

// On/off de la campanita de un producto.
app.post('/api/alertas', requireUser, (req, res) => {
  const ean = String(req.body.ean || '').trim();
  if (!ean) return res.status(400).json({ error: 'Falta el EAN' });
  const activo = req.body.activo === false ? 0 : 1;
  db.prepare(`
    INSERT INTO notificaciones (user_id, ean, activo, umbral_pct, dias_freno, creado_en)
    VALUES (?, ?, ?, ?, ?, ?)
    ON CONFLICT(user_id, ean) DO UPDATE SET activo = excluded.activo
  `).run(req.user.id, ean, activo, ALERTA_UMBRAL_PCT, ALERTA_DIAS_FRENO, now());
  cacheAlertas.clave = '';
  res.json({ success: true, activo: !!activo });
});

app.delete('/api/alertas/:ean', requireUser, (req, res) => {
  db.prepare('DELETE FROM notificaciones WHERE user_id = ? AND ean = ?')
    .run(req.user.id, req.params.ean);
  cacheAlertas.clave = '';
  res.json({ success: true });
});

// Que productos tengo en la campanita (para pintar el icono donde se agreguen).
app.get('/api/alertas', requireUser, (req, res) => {
  // Con el nombre: el panel tiene que decir "Maquina Afeitar Venus", no el EAN.
  // Se toma igual que la watchlist, de `products`.
  const rows = db.prepare(`
    SELECT n.ean, n.activo, n.umbral_pct, n.dias_freno, n.ultimo_aviso,
           p.name, p.brand
    FROM notificaciones n
    LEFT JOIN products p ON p.ean = n.ean
    WHERE n.user_id = ?
  `).all(req.user.id);
  res.json({
    eans: rows.filter(r => r.activo).map(r => r.ean),
    filas: rows,
  });
});

// ---------------- WATCHLIST ----------------
app.get('/api/watchlist', requireUser, (req, res) => {  const rows = db.prepare(`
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
  // El default es 'Favoritos' y NO 'General': el inventario solo muestra
  // 'Favoritos' para la estrella. Con 'General' el producto se guardaba en una
  // lista invisible (la estrella quedaba pintada pero el inventario vacio).
  // `modo-local.js` ya usaba 'Favoritos'; esto los deja iguales.
  const listName = String(req.body.list_name || 'Favoritos').trim() || 'Favoritos';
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

// RENOMBRAR UNA LISTA (seccion 75): mueve todos sus productos al nombre nuevo.
// El nombre de la lista vive en `watchlist.list_name`; renombrar es cambiar
// ese valor en las filas del usuario. Si el nombre nuevo ya existe, se
// MERGEAN (los EAN repetidos quedan en la lista nueva una sola vez) y se
// vacia la vieja: es lo que espera cualquiera al "renombrar a una lista que
// ya existe". 'Favoritos' NO se puede renombrar (es la lista de la estrella y
// la que siempre aparece).
app.post('/api/watchlist/renombrar', requireUser, (req, res) => {
  const viejo = String(req.body.viejo || '').trim();
  const nuevo = String(req.body.nuevo || '').trim();
  if (!viejo || !nuevo) return res.status(400).json({ error: 'Falta el nombre' });
  if (viejo === 'Favoritos' || nuevo === 'Favoritos')
    return res.status(400).json({ error: 'La lista Favoritos no se puede renombrar' });
  if (viejo === nuevo) return res.json({ success: true, movidos: 0 });
  const filas = db.prepare(
    'SELECT ean, note, created_at FROM watchlist WHERE user_id = ? AND list_name = ?')
    .all(req.user.id, viejo);
  if (!filas.length) {
    // lista vacia: no hay filas que mover. El nombre vacio vive en
    // localStorage del cliente, que se encarga.
    return res.json({ success: true, movidos: 0, vacia: true });
  }
  const tx = db.transaction(() => {
    for (const f of filas) {
      db.prepare(`INSERT INTO watchlist (user_id, ean, list_name, note, created_at)
                  VALUES (?, ?, ?, ?, ?)
                  ON CONFLICT(user_id, list_name, ean) DO UPDATE SET note = excluded.note`)
        .run(req.user.id, f.ean, nuevo, f.note, f.created_at);
    }
    db.prepare('DELETE FROM watchlist WHERE user_id = ? AND list_name = ?')
      .run(req.user.id, viejo);
  });
  tx();
  res.json({ success: true, movidos: filas.length });
});

// ELIMINAR UNA LISTA (seccion 78): borra todas las filas de `watchlist` de
// ese usuario con ese list_name. Favoritos no se borra (es la lista de la
// estrella). La lista VACIA vive solo en localStorage (ver modo-local.js).
app.post('/api/watchlist/eliminar', requireUser, (req, res) => {
  const lista = String(req.body.lista || '').trim();
  if (!lista) return res.status(400).json({ error: 'Falta el nombre de la lista' });
  if (lista === 'Favoritos')
    return res.status(400).json({ error: 'La lista Favoritos no se puede eliminar' });
  const r = db.prepare('DELETE FROM watchlist WHERE user_id = ? AND list_name = ?')
    .run(req.user.id, lista);
  res.json({ success: true, borrados: r.changes });
});

// Version del paquete de datos (Nivel local). La PC que no tiene servidor
// pregunta esto para saber si lo que tiene es lo ultimo. Con servidor Node
// siempre dice la fecha real de la base.
app.get('/api/version', (req, res) => {
  const foto = fechaFoto();
  res.json({
    fecha_datos: foto,
    productos: db.prepare('SELECT COUNT(*) c FROM products').get().c,
    modo: 'servidor',
  });
});

// ---------------- BUSQUEDA ----------------
// Nivel 0: sin tildes, sin ñ, todas las palabras en cualquier orden.
//
// El LIKE de antes exigia la FRASE LITERAL Y CONTIGUA sobre el texto crudo:
//   "leche entera"  -> 7 productos   (los 622 que dicen "Entera ... Leche"
//                                     o "Leche ... Entera" quedaban afuera)
//   "serenisima"    -> 120           (perdia los "Serenísima": 23,6% de la
//                                     base tiene tilde o ñ)
//
// El indice se arma UNA vez en memoria y se tira cuando cambia la base, asi
// que la busqueda es un recorrido de arrays, no una consulta SQL con LIKE.
// 37.685 productos = 0,32 s de armado; se paga cada vez que cambia la base,
// no en cada busqueda.
//
// Sin tildes: NFD descompone la letra y el acento, y se tiran las marcas
// combinantes (categoria Unicode Mn). "Serenísima" y "serenisima" quedan
// iguales sin diccionario ni tabla de reemplazos.
function sinTildes(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

// Palabras que no distinguen un producto: conectores y unidades. "x 500 gr"
// aparece en miles de nombres y no aporta nada al buscar.
const PALABRAS_NEUTRAS = new Set((
  'de del la el los las lo con sin por para y e o u a al en '
  + 'gr grs g kg kgs ml cc lt lts l cm mm m2 un uni unid u '
  + 'pack caja bolsa botella envase pote sob sobre display '
  + 'sabor tipo estilo linea'
).split(' ').filter(Boolean));

// ---- Nivel 1: sinonimos ----
// Palabras que las cadenas usan para LO MISMO, agrupadas. Si la consulta trae
// una, se buscan TODAS las del grupo (con OR, no con AND: el producto tiene
// que traer alguna, no todas).
//
// El caso que origino esto: "queso crema" y "queso untable" son el mismo
// producto, pero no comparten la palabra clave. Buscar uno no encontraba el
// otro. Igual "pure" / "pulpa", "jugo" / "juguito", "papel higienico" /
// "papel sanitario".
//
// Solo se agregan grupos donde el reemplazo es seguro. NO van "gaseosa" con
// "bebida" (una bebida puede ser agua) ni "galletita" con "galleta".
// Cada linea es un grupo; se pueden repetir palabras en varios grupos.
const SINONIMOS = `
queso crema | queso untable | untable | queso blanco
pure | pulpa | triturado
jugo | juguito | nectar
papel higienico | papel sanitario | higienico
lavandina | cloro | hipoclorito
detergente | lavavajillas
shampoo | champu
fideos | pastas | pasta seca
arroz | arroz largo fino
azucar | azucar refinada
aceite | aceite de girasol
harina | harina de trigo
galletita | galletitas | galleta
gaseosa | soda | refresco
yerba | yerba mate
cafe | cafe molido
te | te en saquitos
manteca | manteca de crema
dulce de leche | dulce de leche repostero
leche | leche entera | leche larga vida
yogur | yogurt
atun | atun al natural
mermelada | mermeladas | conserva de fruta
jabon | jabon de tocador
desodorante | antitranspirante
pasta dental | dentifrico
panal | panales | pampers
`.trim().split('\n').map(l => l.split('|').map(p => p.trim()).filter(Boolean));

// Indice palabra -> grupo(s) de sinonimos a los que pertenece.
const GRUPOS_POR_PALABRA = new Map();
SINONIMOS.forEach((grupo, i) => {
  for (const palabra of grupo) {
    for (const parte of palabra.split(/\s+/)) {
      const clave = sinTildes(parte);
      if (!GRUPOS_POR_PALABRA.has(clave)) GRUPOS_POR_PALABRA.set(clave, new Set());
      GRUPOS_POR_PALABRA.get(clave).add(i);
    }
  }
});

// Dado un conjunto de palabras de la consulta, devuelve las VARIANTES que
// reemplazan a alguna de esas palabras segun la tabla de sinonimos.
// Cada variante es { grupo, texto, tokens, reemplaza:Set }.
function alternativas(palabras) {
  const grupoPorPrimera = new Map();
  for (const p of palabras) {
    const gs = GRUPOS_POR_PALABRA.get(p);
    if (gs) for (const g of gs) {
      if (!grupoPorPrimera.has(g)) grupoPorPrimera.set(g, new Set());
      grupoPorPrimera.get(g).add(p);
    }
  }

  const extra = [];
  for (const [g, reemplazadas] of grupoPorPrimera) {
    // Las palabras de la consulta que SI pertenecen a este grupo son las que
    // se van a sustituir. Si buscaste "queso untable" y "untable" esta en el
    // grupo, la variante "queso crema" reemplaza a "untable" y conserva
    // "queso" -> tokens ["queso","crema"].
    const base = palabras.filter(p => !reemplazadas.has(p));
    for (const variante of SINONIMOS[g]) {
      const tokensVar = variante.split(/\s+/).map(sinTildes).filter(Boolean);
      // Lo que queda de la consulta + la variante, sin repetir.
      const tokens = [...new Set(base.concat(tokensVar))]
        .filter(t => !PALABRAS_NEUTRAS.has(t));
      if (!tokens.length) continue;
      // Si la variante no aporta NADA nuevo (todas sus palabras ya estaban),
      // no es una busqueda distinta: se saltea.
      const aporta = tokensVar.some(t => !palabras.includes(t));
      if (!aporta) continue;
      // Si la consulta YA contenia todas las palabras de la variante, el
      // patron es identico al original: se saltea.
      if (tokensVar.every(t => palabras.includes(t))) continue;
      extra.push({ grupo: g, tokens });
    }
  }
  return extra;
}

let indiceBusqueda = null;   // { sello, items: [{ean, palabras:Set, norm}] }

// Cache del COUNT de /api/products: { claveDeFiltros: total }.
// Se invalida solo cuando cambia la base (el sello incluye updated_at).
const cacheConteo = new Map();

// Cache del listado de categorias: { sello, lista }.
let cacheCategorias = { sello: null, lista: [] };

// Cache de /api/stats: { sello, datos }.
let cacheStats = { sello: null, datos: {} };

// Metricas del cache del COUNT (para el endpoint ?diag=1).
let conteoCacheado = 0;
const tiemposConteo = [];
let selloBusqueda = '';

// Sello del indice: si cambia el conteo o la fecha de actualizacion, se rehace.
// No miro hashes ni triggers; con esto alcanza porque la base se reescribe
// entera en cada actualizacion diaria.
//
// Se cachea 5 segundos: lo llaman /api/stats, /api/categories y cada busqueda,
// y recorrer la tabla en cada request costaba 7 ms de los cuales no se
// aprovechaba nada (la base cambia una vez por dia).
let selloCache = { valor: null, hasta: 0 };
function selloDeLaBase() {
  const ahora = Date.now();
  if (selloCache.valor !== null && ahora < selloCache.hasta) return selloCache.valor;
  try {
    const r = db.prepare(
      "SELECT COUNT(*) c, COALESCE(MAX(updated_at), '') u FROM products"
    ).get();
    selloCache = { valor: `${r.c}:${r.u}`, hasta: ahora + 5000 };
    return selloCache.valor;
  } catch (e) {
    return '';
  }
}

// El nombre que publica CADA cadena sale del link del producto (el slug), que
// es la unica fuente por cadena que tenemos en la base.
// COTO usa links tipo `R-00247555-00247555-200` y Carrefour a veces deja solo
// `p`: esos no traen nombre y se descartan (devuelve '').
//
// TIENE QUE ESTAR DEFINIDA ANTES DE construirIndice(). El indice de busqueda
// la usa para indexar los nombres de cada cadena, y como se construye en el
// primer request, una declaracion mas abajo daba
// "nombreDesdeLink is not defined" y rompia TODA busqueda.
function nombreDesdeLink(link) {
  if (!link) return '';
  let partes = String(link).replace(/\/+$/, '').split('/').filter(Boolean);
  // Carrefour y Jumbo terminan en `.../slug/p`: el ultimo tramo es `p`.
  if (partes.length && /^p$/i.test(partes[partes.length - 1])) partes.pop();
  let slug = partes[partes.length - 1] || '';
  if (!slug) return '';

  // ATOMO. Sus links son `.../61316-budin-celiac-smams-marmolado-250-grs-7798181510113.html`:
  // el nombre viene con el SKU adelante y el EAN atras, y termina en `.html`.
  if (/\.html?$/i.test(slug)) {
    slug = slug.replace(/\.html?$/i, '');
    slug = slug.replace(/^\d+-/, '');          // SKU adelante
    slug = slug.replace(/-+\d{12,14}$/, '');   // EAN atras
  }

  // Los links de COTO son codigos: R-00247555-00247555-200. No traen nombre.
  const limpio = slug.replace(/-[0-9a-z]+$/i, '').replace(/-+/g, ' ').trim();
  if (!/[a-z]{3,}/i.test(limpio)) return '';
  return limpio;
}

function crearItemBusqueda(f, nombresLinkRaw) {
  const nombreNorm = sinTildes(f.name);
  const marcaNorm = sinTildes(f.brand);
  const palabras = new Set();
  for (const p of nombreNorm.split(/[^a-z0-9]+/)) {
    if (p.length >= 3 && !PALABRAS_NEUTRAS.has(p)) palabras.add(p);
  }
  for (const p of marcaNorm.split(/[^a-z0-9]+/)) {
    if (p.length >= 3 && !PALABRAS_NEUTRAS.has(p)) palabras.add(p);
  }
  const nombresLink = (nombresLinkRaw || []).map(sinTildes);
  for (const nl of nombresLink) {
    for (const p of nl.split(/[^a-z0-9]+/)) {
      if (p.length >= 3 && !PALABRAS_NEUTRAS.has(p)) palabras.add(p);
    }
  }
  const sueltas = new Set();
  for (const p of nombreNorm.split(/[^a-z0-9]+/)) {
    if (p.length <= 2) sueltas.add(p);
  }
  const eanNorm = String(f.ean || '').toLowerCase();
  if (eanNorm) palabras.add(eanNorm);
  return { ean: f.ean, eanNorm, palabras, sueltas, nombre: nombreNorm,
           marca: marcaNorm, nombresLink };
}

function construirIndice() {
  const filas = db.prepare(
    "SELECT ean, name, brand FROM products WHERE name != 'Sin nombre'"
  ).all();

  // NOMBRES DE CADA CADENA.
  //
  // La pagina NO muestra siempre `products.name`: cuando una cadena gana en
  // precio, muestra el nombre de ESA cadena (sacado de su link). Caso real:
  //   products.name          -> "Caramelos Rellenos Splash Extreme 30 Gr Mogul"
  //   nombre que se ve (VEA) -> "Caramelos Rellenos Splash Mogul Masti Extreme"
  // Buscar el texto que se ve devolvia 0 resultados, porque el indice solo
  // tenia el de `products.name`.
  //
  // Se agregan TODOS los nombres de link al set de palabras del producto: asi
  // se lo encuentra por cualquiera de los nombres con los que aparece.
  const porEan = {};
  const links = db.prepare(
    "SELECT ean, link FROM store_prices WHERE link IS NOT NULL AND link != ''"
  ).all();
  for (const l of links) {
    const n = nombreDesdeLink(l.link);
    if (n) (porEan[l.ean] = porEan[l.ean] || []).push(n);
  }

  const items = filas.map(f => crearItemBusqueda(f, porEan[f.ean] || []));
  return { sello: selloDeLaBase(), items };
}

function indice() {
  const actual = selloDeLaBase();
  if (!indiceBusqueda || indiceBusqueda.sello !== actual) {
    indiceBusqueda = construirIndice();
  }
  return indiceBusqueda;
}

function itemsCandidatosFts(patrones) {
  const tokens = new Set();
  for (const pat of patrones) for (const t of pat.tokens) tokens.add(t);
  const candidatos = new Set();
  for (const t of tokens) {
    if (!/^[a-z0-9]+$/.test(t)) continue;
    try {
      const filas = db.prepare(
        "SELECT ean FROM products_fts WHERE products_fts MATCH ?"
      ).all('"' + t + '"*');
      for (const f of filas) candidatos.add(f.ean);
    } catch (_) {}
    try {
      const filas = db.prepare(
        "SELECT ean FROM products_fts WHERE name LIKE ? OR brand LIKE ? OR links LIKE ?"
      ).all('%' + t + '%', '%' + t + '%', '%' + t + '%');
      for (const f of filas) candidatos.add(f.ean);
    } catch (_) {}
  }
  if (!candidatos.size) return [];
  const eans = [...candidatos];
  const filas = [];
  const links = [];
  for (let i = 0; i < eans.length; i += 500) {
    const chunk = eans.slice(i, i + 500);
    const ph = chunk.map(() => '?').join(',');
    filas.push(...db.prepare(
      `SELECT ean, name, brand FROM products WHERE ean IN (${ph}) AND name != 'Sin nombre'`
    ).all(...chunk));
    links.push(...db.prepare(
      `SELECT ean, link FROM store_prices WHERE ean IN (${ph}) AND link IS NOT NULL AND link != ''`
    ).all(...chunk));
  }
  const porEan = {};
  for (const l of links) {
    const n = nombreDesdeLink(l.link);
    if (n) (porEan[l.ean] = porEan[l.ean] || []).push(n);
  }
  return filas.map(f => crearItemBusqueda(f, porEan[f.ean] || []));
}

// Devuelve los EANs que coinciden, ORDENADOS por relevancia.
// La consulta se parte en palabras y se exige que esten TODAS (AND), en
// cualquier orden y en cualquier parte del nombre o de la marca: es lo que
// hace que "queso crema" tambien traiga "Crema de Queso".
//
// Relevancia, de mayor a menor:
//   1. coincide la consulta literal     (1000+ de base)
//   2. coincide un SINONIMO             (40 de base, va SIEMPRE debajo)
//   3. la frase completa aparece tal cual en el nombre
//   4. la frase aparece al principio del nombre
//   5. cuantas palabras coinciden (mas palabras, mas arriba)
//   6. el nombre mas corto (el producto "base" antes que sus variantes)
// Asi buscar "queso crema" devuelve primero los quesos crema DE VERDAD y
// despues los untables, nunca al reves.
// `limite`: cuantos EANs devolver como maximo (los mas relevantes). Se corta
// aca y no en SQL porque el IN (...) con miles de parametros no escala.
function buscarNivel0(consulta, limite) {
  const limpia = sinTildes(String(consulta || '')).trim();
  if (!limpia) return null;

  // Las palabras de 1-2 letras NO se pueden exigir: el indice guarda solo
  // las de 3+, asi que "t" y "l" (de "Vaso T/l Valencia") nunca estarian y la
  // busqueda devolvia 0. Antes se exigian igual y un nombre PEGADO de la ficha
  // del super no encontraba nada, mientras "vaso valencia" funcionaba.
  // Se usan como PISTA (suman puntos si coinciden) pero no como requisito.
  const todas = limpia.split(/[^a-z0-9]+/).filter(Boolean);
  const palabras = todas.filter(p => p.length >= 3 && !PALABRAS_NEUTRAS.has(p));
  const cortas = todas.filter(p => p.length <= 2);
  // Si la consulta era SOLO siglas ("t l"), se exige alguna igual: sin esto
  // cualquier cosa coincidiria.
  if (!palabras.length) {
    if (!cortas.length) return null;
    return buscarSoloCortas(cortas, limite);
  }

  const frase = limpia.replace(/[^a-z0-9]+/g, ' ').trim();
  const primera = palabras[0];

  // Cada "patron" es una forma de buscar: la original y cada sinonimo.
  //   tokens: palabras que tienen que estar TODAS
  //   sinonimo: true si viene de la tabla de sinonimos
  const patrones = [{ tokens: palabras, sinonimo: false }];
  for (const alt of alternativas(palabras)) {
    patrones.push({ tokens: alt.tokens, sinonimo: true });
  }
  const items = HAS_FTS ? itemsCandidatosFts(patrones) : indice().items;

  const resultados = [];

  for (const it of items) {
    let mejor = null;
    for (const pat of patrones) {
      // AND: si falta una sola palabra del patron, no es candidato.
      let faltan = 0;
      let coinciden = 0;
      for (const p of pat.tokens) {
        if (it.palabras.has(p)) coinciden++;
        else faltan++;
      }
      // Tolerancia: si TODAS las palabras coinciden, entran. Si falta alguna,
      // solo se acepta cuando falta UNA de muchas (3+ palabras): asi
      // "vaso valencia 395 ml" encuentra "Vaso T/l Valencia 395 Ml" aunque
      // una palabra este escrita distinto, sin que la busqueda se vuelva vaga.
      const maxFaltan = pat.tokens.length >= 3 ? 1 : 0;
      if (faltan > maxFaltan) continue;

      // Las palabras de 3+ letras tambien valen como substring, asi
      // "casancre" encuentra "Casancrem" sin esperar al prefijo exacto.
      let sub = true;
      for (const p of pat.tokens) {
        if (it.palabras.has(p)) continue;   // ya coincide exacto
        if (p.length >= 3 && !it.nombre.includes(p) && !it.marca.includes(p)) {
          sub = false; break;
        }
      }
      if (!sub) continue;

      let puntos = pat.sinonimo ? 40 : 1000;
      if (!pat.sinonimo) {
        if (it.nombre === frase) puntos += 1000;
        else if (it.nombre.startsWith(frase)) puntos += 500;
        else if (it.nombre.includes(frase)) puntos += 250;
        // El nombre que MUESTRA la pagina puede ser el de una cadena, distinto
        // del de `products.name`. Coincidir con ese vale casi como coincidir
        // con el nombre global: es el texto que el usuario tiene a la vista.
        for (const nl of it.nombresLink) {
          if (nl === frase) { puntos += 900; break; }
          if (nl.startsWith(frase)) { puntos += 450; break; }
          if (nl.includes(frase)) { puntos += 220; break; }
        }
        if (it.nombre.startsWith(primera)) puntos += 60;
      }
      puntos += coinciden * 10;
      // PISTA por siglas y numeros sueltos: "t", "l", "395" no se exigen, pero
      // si estan en el nombre, ese producto va antes. Asi pegar el nombre de la
      // ficha ("Vaso T/l Valencia 395 Ml") deja primero el producto exacto en
      // vez de mezclarlo con todos los "vaso valencia".
      // Se compara contra las PALABRAS del nombre, no como substring: `t`
      // aparece dentro de "tableado" o "facetado" y sumaba para cualquiera.
      let pistas = 0;
      for (const c of cortas) {
        if (it.palabras.has(c) || it.sueltas.has(c)) pistas++;
      }
      puntos += pistas * 25;
      // Los numeros de 3+ cifras (tamanos, modelos) tambien desempatan.
      for (const p of pat.tokens) {
        if (/^\d{2,}$/.test(p) && it.nombre.includes(p)) puntos += 15;
      }
      // El EAN exacto gana siempre: pegar un codigo de barras tiene que dejar
      // ese producto PRIMERO, aunque su nombre no tenga ninguna palabra de la
      // consulta. Es la forma de buscar mas precisa que hay.
      if (pat.tokens.length === 1 && pat.tokens[0] === it.eanNorm) puntos += 5000;
      puntos -= Math.min(it.nombre.length, 200) / 10;   // nombre corto primero

      if (!mejor || puntos > mejor.puntos) mejor = { puntos };
    }
    if (mejor) resultados.push({ ean: it.ean, puntos: mejor.puntos });
  }

  resultados.sort((a, b) => b.puntos - a.puntos);
  const total = resultados.length;
  const tope = limite && limite > 0 ? limite : total;
  const eans = resultados.slice(0, tope).map(r => r.ean);
  return { eans, total };
}

// Consulta hecha SOLO de siglas o numeros cortos ("t", "l", "4x4"). No hay
// palabra de 3+ letras que exigir, asi que se pide que el nombre las tenga.
function buscarSoloCortas(cortas, limite) {
  const { items } = indice();
  const resultados = [];
  for (const it of items) {
    let hay = 0;
    for (const c of cortas) {
      const re = new RegExp(`(^|[^a-z0-9])${c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^a-z0-9]|$)`);
      if (re.test(it.nombre)) hay++;
    }
    if (!hay) continue;
    resultados.push({ ean: it.ean, puntos: hay * 100 - it.nombre.length / 10 });
  }
  resultados.sort((a, b) => b.puntos - a.puntos);
  const total = resultados.length;
  const tope = limite && limite > 0 ? limite : total;
  return { eans: resultados.slice(0, tope).map(r => r.ean), total };
}

// ---------------- DATOS ----------------
// Supermercados activos, en el orden en que se muestran.
// La lista de supermercados. Incluye los locales propios, pero SOLO los que
// puede ver quien pregunta: los de los 5 supers son de todos, y cada local es
// de su dueño (paso 8). Sin usuario (paquete estatico, avisos) van solo los 5.
function SUPERS(userId) {
  const filas = db.prepare(
    'SELECT id, nombre, color, orden FROM stores WHERE activo = 1 ORDER BY orden'
  ).all();
  if (userId === undefined || userId === null) {
    return filas.filter(s => !String(s.id).startsWith('loc_'));
  }
  const mios = new Set(db.prepare(
    'SELECT id FROM locations WHERE owner_id = ?').all(userId).map(l => l.id));
  return filas.filter(s => !String(s.id).startsWith('loc_') || mios.has(s.id));
}

// Precios de varios EANs de una sola vez: { ean: { vea: {...}, coto: {...} } }
// Una consulta por vez y no N+1, porque la watchlist puede traer 200.
//
// `sinManuales`: si viene un user_id, se SALTEAN los precios que ese usuario
// cargo a mano sobre un super de los 5. Es lo que hace el switch "Mostrar en
// comparaciones" (paso 8). Sin esto, el listado devolvia igual el precio manual
// y el switch no cambiaba nada a la vista, aunque la CTE de diferencias si lo
// respetaba: la pagina mostraba una cosa y calculaba otra.
function preciosDe(eans, sinManuales) {
  if (!eans || !eans.length) return {};
  const vistos = [...new Set(eans)];
  const ph = vistos.map(() => '?').join(',');
  let sql = `SELECT ean, store_id, price, unit_price, link, available, discount, sku
             FROM store_prices WHERE ean IN (${ph})`;
  const args = [...vistos];
  if (sinManuales) {
    sql += ` AND NOT EXISTS (SELECT 1 FROM manual_products mm
             WHERE mm.ean = store_prices.ean AND mm.store_id = store_prices.store_id
               AND mm.owner_id = ?)`;
    args.push(sinManuales);
  }
  const filas = db.prepare(sql).all(...args);
  const out = {};
  for (const f of filas) {
    (out[f.ean] = out[f.ean] || {})[f.store_id] = {
      price: f.price, unit_price: f.unit_price, link: f.link,
      available: f.available, discount: f.discount,
      // Codigo interno de la cadena. Hoy solo Atomo lo publica.
      sku: f.sku || null,
      tipo_dto: tipoDescuento(f.discount),
    };
  }
  return out;
}

// El descuento "N%Dto" es un precio; 2x1/3x2/2da/Pago son condicionales y no
// cambian el precio de una unidad. Se separan porque el switch de promos
// "Sin promos" tiene que saber que descuento es real y cual no.
const DTO_DIRECTO = /^\s*-?\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:dto)?\s*$/i;
// COTO publica TAMBIEN "1 Pago 20%": es un descuento por medio de pago, no un
// precio de gondola. Con el "pagos?\s" original pasaba como directo.
// "70% 2da" es "la segunda al 70%", o sea condicional: hay que matchearlo
// ANTES que el patron de "N%Dto", que si no lo toma como 70% de descuento.
const DTO_CONDICIONAL = /x\d+$|\d+\s*2da$|pagos?\s|\bpago\b|\d+\s*%\s*2da\b/i;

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
app.get('/api/stores', usuarioOpcional, (req, res) => {
  // Con sesion entran sus locales propios; sin sesion, solo los 5 supers.
  const lista = SUPERS(req.user ? req.user.id : null).map(s => ({
    ...s, es_local: String(s.id).startsWith('loc_'),
  }));
  res.json(lista);
});

// --- Localidades y sucursales ---
// Lista de localidades de Mendoza para el selector de bienvenida.
app.get('/api/localidades', (req, res) => {
  const s = leerSucursales();
  if (!s) return res.status(404).json({ error: 'sin sucursales.json' });
  res.json({
    localidades: s.localidades || [],
    por_defecto: 'Mendoza Capital',
  });
});

// Todo lo de una localidad: la zona de VEA y las sucursales de cada super.
app.get('/api/sucursales/:localidad', (req, res) => {
  const s = leerSucursales();
  if (!s) return res.status(404).json({ error: 'sin sucursales.json' });
  const pedida = req.params.localidad;
  // Comparacion sin acentos ni mayusculas: el usuario escribe "Guaymallen" y
  // en el archivo esta "Guaymallén".
  const plano = (t) => String(t || '').toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
  const localidad = (s.localidades || []).find(l => plano(l) === plano(pedida));
  if (!localidad) {
    return res.status(404).json({
      error: 'localidad desconocida',
      localidades: s.localidades || [],
    });
  }
  const zonaVea = (s.vea && s.vea.por_localidad || {})[localidad]?.zona;
  const zona = zonaVea && s.vea.zonas ? s.vea.zonas[zonaVea] : null;

  const misma = (sup) => (s[sup]?.sucursales || [])
    .filter(x => plano(x.localidad) === plano(localidad));

  res.json({
    localidad,
    vea: {
      filtra_precio: Boolean(s.vea?.filtra_precio),
      zona: zonaVea || null,
      seller: zona?.seller || null,
      puntos: (zona?.puntos || []).map(p => p.nombre),
    },
    carrefour: { filtra_precio: false, sucursales: misma('carrefour') },
    jumbo: { filtra_precio: false, sucursales: misma('jumbo') },
    coto: { filtra_precio: false, sucursales: misma('coto') },
    atomo: { filtra_precio: false, sucursales: misma('atomo') },
  });
});

// Cuando se actualizo por ULTIMA VEZ cada super.
// `store_prices.updated_at` no sirve: load.py lo pisa con la hora de la carga,
// asi que los cinco quedan iguales aunque uno haya fallado hace dias. La fecha
// real esta en `price_history`, que escribe cada scraper con lo que bajó ese dia.
app.get('/api/actualizacion', (req, res) => {
  if (HAS_ACTUALIZACION) {
    const filasAct = db.prepare('SELECT store_id, fecha, puntos, al_dia FROM actualizacion').all();
    const outAct = {};
    let fechaMax = null;
    for (const f of filasAct) {
      if (f.fecha && (!fechaMax || f.fecha > fechaMax)) fechaMax = f.fecha;
      outAct[f.store_id] = { fecha: f.fecha, puntos: f.puntos, al_dia: !!f.al_dia };
    }
    for (const s of SUPERS()) {
      if (!outAct[s.id]) outAct[s.id] = { fecha: null, puntos: 0, al_dia: false };
    }
    return res.json({ fecha_datos: fechaMax, supers: outAct });
  }
  const hoy = db.prepare('SELECT MAX(date) d FROM price_history').get().d;
  const filas = db.prepare(`
    SELECT store_id, MAX(date) AS fecha, COUNT(*) AS puntos
    FROM price_history
    WHERE available = 1 AND price > 0
    GROUP BY store_id
  `).all();
  const out = {};
  for (const f of filas) {
    out[f.store_id] = {
      fecha: f.fecha,
      puntos: f.puntos,
      al_dia: f.fecha === hoy,
    };
  }
  // Un super sin datos igual tiene que figurar, marcado como viejo.
  for (const s of SUPERS()) {
    if (!out[s.id]) out[s.id] = { fecha: null, puntos: 0, al_dia: false };
  }
  res.json({ fecha_datos: hoy, supers: out });
});

app.get('/api/stats', usuarioOpcional, (req, res) => {
  // Estos numeros solo cambian con la actualizacion diaria, asi que se cachean
  // con el mismo sello que el total del listado. Medido: 650 ms sin cache.
  const sello = selloDeLaBase();
  if (cacheStats.sello !== sello) {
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
    cacheStats = { sello, datos: { total, comparables: comp, updated_at: upd } };
  }
  res.json({
    ...cacheStats.datos,
    stores: SUPERS(req.user ? req.user.id : null),
    ...(HAS_IMAGE_URL ? { modo: 'local' } : {}),
  });
});

app.get('/api/health', usuarioOpcional, (req, res) => {
  // Un super esta sano si tiene muchos productos con stock. Si trajo poco o
  // nada, el semaforo tiene que avisar antes de que la mama vea la pagina vacia.
  const filas = db.prepare(`
    SELECT store_id, COUNT(*) c FROM store_prices WHERE available = 1 GROUP BY store_id
  `).all();
  const conteo = Object.fromEntries(filas.map(f => [f.store_id, f.c]));
  // SWITCH "Mostrar en rankings" (paso 8): si el usuario lo apago, sus precios
  // manuales no cuentan en el conteo de cada super. No se borra nada.
  const ocultarRank = req.user && !configManual(req.user.id).en_rankings;
  let manualesDelSuper = null;
  if (ocultarRank) {
    const m = db.prepare(`
      SELECT store_id, COUNT(*) c FROM manual_products
      WHERE owner_id = ? AND store_id NOT LIKE 'loc\\_%' ESCAPE '\\'
      GROUP BY store_id
    `).all(req.user.id);
    manualesDelSuper = Object.fromEntries(m.map(f => [f.store_id, f.c]));
  }
  const salida = {};
  for (const s of SUPERS(req.user ? req.user.id : null)) {
    let n = conteo[s.id] || 0;
    if (manualesDelSuper && manualesDelSuper[s.id]) {
      n = Math.max(0, n - manualesDelSuper[s.id]);
    }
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

// ---------------- PRODUCTOS MANUALES (paso 7, seccion 39) ----------------
// Un producto manual es un precio que carga una persona porque el super no lo
// vende online o el scraper no lo trae. Se guarda en las MISMAS tablas que los
// demas (`products` + `store_prices`) para que la pagina lo muestre sin tocar
// el listado, y ademas en `manual_products`, que es lo que le dice a `load.py`
// que no lo borre en la proxima actualizacion.
//
// EL EAN SINTETICO: si la persona no escribe un EAN, se genera uno.
//   ANTES: `manual_${Date.now()}` -> cambiaba en cada carga y no se podia
//   volver a encontrar para editar. Ahora: `manual_<id>`, con el id del
//   contador de la fila. Es estable y unico.

// Valida lo que llega del formulario. Devuelve {error} o los datos limpios.
//
// DOS FORMAS DE CARGAR (paso 8):
//   1. Producto del CATALOGO: se elige del buscador y `producto_ean` trae su
//      EAN. El precio que se cargue es un precio MAS de ese producto, para un
//      super existente o para un local propio.
//   2. Producto NUEVO: no existe en el catalogo; se crea con su nombre.
function leerManual(body) {
  const productoEan = String(body.producto_ean || '').trim() || null;
  const name = String(body.name || '').trim();
  if (!productoEan && !name) return { error: 'Falta el nombre del producto' };
  if (name.length > 200) return { error: 'El nombre es demasiado largo' };

  // EL PRECIO: solo numeros. Se aceptan coma decimal y se limpian simbolos,
  // pero nada que no sea un numero positivo.
  const bruto = String(body.price ?? '').trim().replace(',', '.');
  if (!/^\d+(\.\d{1,2})?$/.test(bruto)) {
    return { error: 'El precio tiene que ser un número (ej: 1500 o 1500.50)' };
  }
  const price = Number(bruto);
  if (!Number.isFinite(price) || price <= 0) {
    return { error: 'El precio tiene que ser un número mayor que 0' };
  }
  if (price > 100000000) return { error: 'El precio es demasiado alto' };

  // El EAN es opcional. Si viene, se guardan solo los dígitos y se controla
  // que no sea uno que ya existe como producto del scraper: pisarlo mezclaría
  // el precio manual con el del super y después nadie sabría cuál es cuál.
  const eanBruto = String(body.ean || '').trim();
  let ean = null;
  if (eanBruto) {
    if (!/^\d{8,14}$/.test(eanBruto)) {
      return { error: 'El EAN tiene que ser de 8 a 14 dígitos (o dejalo vacío)' };
    }
    ean = eanBruto;
  }

  const storeId = String(body.supermarket || '');
  const superConocido = db.prepare('SELECT id, nombre FROM stores WHERE id = ?')
    .get(storeId);
  // Los locales propios viven en `stores` con id 'loc_...': hay que confirmar
  // que sean DEL USUARIO antes de aceptarlos.
  const local = storeId.startsWith('loc_')
    ? db.prepare('SELECT id FROM locations WHERE id = ? AND owner_id = ?')
      .get(storeId, body._owner)
    : null;
  if (!superConocido || (storeId.startsWith('loc_') && !local)) {
    return { error: 'Elegí un supermercado o un local válido' };
  }
  const store = { id: storeId, nombre: superConocido.nombre };

  const brand = String(body.brand || '').trim().slice(0, 100) || '';

  // Si es un producto del catalogo, el nombre y la marca salen de ahi.
  if (productoEan) {
    const p = db.prepare('SELECT name, brand FROM products WHERE ean = ?')
      .get(productoEan);
    if (!p) return { error: 'Ese producto ya no está en el catálogo' };
    // Y NO se puede cargar un precio manual sobre un super de los 5: ese
    // precio lo escribe el scraper todos los dias en `store_prices`, que es la
    // MISMA fila. Guardarlo ahi lo pisaria el scraper (y mientras tanto
    // mentiria a todos). Un precio propio va en un local propio.
    if (!storeId.startsWith('loc_')) {
      return { error: 'Para un producto del catálogo, elegí uno de tus locales. ' +
                      'El precio del super lo trae la actualización diaria.' };
    }
    return { name: p.name, brand: p.brand || '', price, ean: null,
             productoEan, store };
  }
  return { name, brand, price, ean, productoEan: null, store };
}

// ¿De quién es este producto manual? Se busca por EAN y super.
// Devuelve la fila de `manual_products` o undefined.
function duenoManual(ean, storeId) {
  return db.prepare(
    'SELECT owner_id FROM manual_products WHERE ean = ? AND store_id = ?')
    .get(ean, storeId);
}

// Guarda (o actualiza) el precio de un manual. Sirve para el producto nuevo y
// para el que se "matcheo" del catalogo: en los dos casos el precio vive en
// store_prices, igual que el de cualquier super.
function escribirPrecio(ean, storeId, price, ts) {
  db.prepare(`
    INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, updated_at)
    VALUES (?, ?, ?, ?, NULL, 1, ?)
    ON CONFLICT(ean, store_id) DO UPDATE SET
      price=excluded.price, unit_price=excluded.unit_price,
      available=1, updated_at=excluded.updated_at
  `).run(ean, storeId, price, price, ts);
  const hoy = ts.split('T')[0];
  db.prepare(`
    INSERT INTO price_history (ean, date, store_id, price, unit_price, available)
    VALUES (?, ?, ?, ?, ?, 1)
    ON CONFLICT(ean, date, store_id) DO UPDATE SET
      price=excluded.price, unit_price=excluded.unit_price, available=1
  `).run(ean, hoy, storeId, price, price);
}

// Lista los productos manuales del usuario. Es lo que alimenta la pestaña
// "Editar": sin esto la pestaña no tendría qué mostrar.
app.get('/api/manual_product', requireUser, (req, res) => {
  const rows = db.prepare(`
    SELECT m.ean, m.store_id, m.created_at, m.updated_at, m.producto_ean,
           p.name, p.brand,
           sp.price, sp.available
    FROM manual_products m
    LEFT JOIN products p      ON p.ean = m.ean
    LEFT JOIN store_prices sp ON sp.ean = m.ean AND sp.store_id = m.store_id
    WHERE m.owner_id = ?
    ORDER BY m.created_at DESC
  `).all(req.user.id);

  // Para los manuales de locales propios, el nombre del local.
  const locales = {};
  for (const l of db.prepare(
    'SELECT id, nombre FROM locations WHERE owner_id = ?').all(req.user.id)) {
    locales[l.id] = l.nombre;
  }

  res.json({
    productos: rows.map(r => ({
      ean: r.ean,
      name: r.name || '(sin nombre)',
      brand: r.brand || '',
      supermarket: r.store_id,
      supermarket_nombre: locales[r.store_id] || r.store_id,
      es_local: !!locales[r.store_id],
      // true si es un precio MAS de un producto que ya existe en el catalogo
      del_catalogo: !!r.producto_ean,
      price: r.price,
      available: !!r.available,
      created_at: r.created_at,
      updated_at: r.updated_at,
      // `true` cuando el EAN lo escribio la persona y coincide con un producto
      // que también trae un scraper: el precio manual convive con el del súper.
      ean_propio: !String(r.ean).startsWith('manual_'),
    })),
  });
});

// Los precios que el catalogo YA trae para un producto. Es lo que alimenta el
// selector "usar un precio del catálogo" del formulario.
app.get('/api/manual_product/precios/:ean', requireUser, (req, res) => {
  const ean = String(req.params.ean);
  const rows = db.prepare(`
    SELECT sp.store_id, sp.price, s.nombre
    FROM store_prices sp
    JOIN stores s ON s.id = sp.store_id
    WHERE sp.ean = ? AND sp.available = 1 AND sp.price > 0
    ORDER BY sp.price ASC
  `).all(ean);
  res.json({
    precios: rows.map(r => ({
      supermarket: r.store_id, nombre: r.nombre, price: r.price,
    })),
  });
});

app.post('/api/manual_product', requireUser, (req, res) => {
  const d = leerManual({ ...req.body, _owner: req.user.id });
  if (d.error) return res.status(400).json({ error: d.error });

  try {
    const ts = now();

    // Si el EAN ya es un producto del scraper, NO se puede reclamar como manual:
    // `load.py` lo pisa en cada actualización y el precio manual se perdería sin
    // aviso. Es mejor decirlo que dejar que el dato desaparezca en silencio.
    if (d.ean) {
      const delScraper = db.prepare(
        'SELECT 1 FROM store_prices WHERE ean = ? AND link IS NOT NULL LIMIT 1')
        .get(d.ean);
      if (delScraper && !duenoManual(d.ean, d.store.id)) {
        return res.status(409).json({
          error: 'Ese EAN ya es un producto de los catálogos y el súper le pisa ' +
                 'el precio en cada actualización. Dejá el EAN vacío para ' +
                 'cargarlo como producto propio.',
        });
      }
    }

    // Un mismo producto + local + dueño no se carga dos veces: eso es editar.
    // Para el producto del catalogo, la clave es el EAN del catalogo.
    const claveExistente = d.productoEan || d.ean;
    if (claveExistente) {
      const ya = db.prepare(
        'SELECT 1 FROM manual_products WHERE ean = ? AND store_id = ? AND owner_id = ?')
        .get(claveExistente, d.store.id, req.user.id);
      if (ya) {
        return res.status(409).json({
          error: 'Ya cargaste ese producto para ese super o local. Editá el ' +
                 'precio desde la pestaña Editar.',
        });
      }
    }

    const crear = db.transaction(() => {
      let ean = d.productoEan || d.ean;
      if (!ean) {
        // EAN sintetico estable: `manual_<id>`, con el id del contador de la
        // fila. Se hace dentro de la transaccion para que dos pedidos
        // simultaneos no se queden con el mismo numero.
        const info = db.prepare(
          'INSERT INTO manual_products (ean, store_id, owner_id, created_at, updated_at) ' +
          "VALUES ('', ?, ?, ?, ?)").run(d.store.id, req.user.id, ts, ts);
        ean = `manual_${info.lastInsertRowid}`;
        db.prepare('DELETE FROM manual_products WHERE rowid = ?').run(info.lastInsertRowid);

        db.prepare(`
          INSERT INTO products (ean, name, brand, cats, updated_at, quarantine)
          VALUES (?, ?, ?, '[]', ?, 0)
          ON CONFLICT(ean) DO UPDATE SET name=excluded.name, brand=excluded.brand,
            updated_at=excluded.updated_at, quarantine=0, quarantine_reason=NULL
        `).run(ean, d.name, d.brand, ts);
      }

      escribirPrecio(ean, d.store.id, d.price, ts);

      db.prepare(`
        INSERT INTO manual_products
          (ean, store_id, owner_id, created_at, updated_at, producto_ean)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean, store_id, owner_id) DO UPDATE SET updated_at=excluded.updated_at
      `).run(ean, d.store.id, req.user.id, ts, ts, d.productoEan);

      return ean;
    });

    res.json({ success: true, ean: crear() });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Editar un producto manual. Solo el dueño, y solo lo suyo.
app.put('/api/manual_product/:ean', requireUser, (req, res) => {
  const ean = String(req.params.ean);
  const esMio = db.prepare(
    'SELECT store_id, producto_ean FROM manual_products WHERE ean = ? AND owner_id = ?')
    .get(ean, req.user.id);
  if (!esMio) return res.status(404).json({ error: 'No es un producto manual tuyo' });

  // Si es un precio de un producto del catalogo, no se puede convertir en otro
  // producto: se editan el precio y el super/local.
  const cuerpo = { ...req.body, _owner: req.user.id };
  if (esMio.producto_ean) {
    cuerpo.producto_ean = esMio.producto_ean;
    cuerpo.name = '';
  }
  const d = leerManual(cuerpo);
  if (d.error) return res.status(400).json({ error: d.error });

  try {
    const ts = now();
    const guardar = db.transaction(() => {
      // El nombre y la marca solo se tocan si es un producto inventado.
      if (!esMio.producto_ean) {
        db.prepare('UPDATE products SET name = ?, brand = ?, updated_at = ?, ' +
                   'quarantine = 0, quarantine_reason = NULL WHERE ean = ?')
          .run(d.name, d.brand, ts, ean);
      }

      // Si cambió de súper o de local, se mueve el precio y la marca de dueño.
      if (d.store.id !== esMio.store_id) {
        db.prepare('DELETE FROM store_prices WHERE ean = ? AND store_id = ?')
          .run(ean, esMio.store_id);
        db.prepare('DELETE FROM manual_products WHERE ean = ? AND owner_id = ?')
          .run(ean, req.user.id);
      }

      escribirPrecio(ean, d.store.id, d.price, ts);

      db.prepare(`
        INSERT INTO manual_products
          (ean, store_id, owner_id, created_at, updated_at, producto_ean)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean, store_id, owner_id) DO UPDATE SET
          updated_at=excluded.updated_at, producto_ean=excluded.producto_ean
      `).run(ean, d.store.id, req.user.id, ts, ts, esMio.producto_ean || null);
    });
    guardar();
    res.json({ success: true, ean });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Borrar un producto manual. Se lleva su precio y su historial: si quedara el
// historial, el gráfico mostraría un producto que ya no está en ninguna lista.
app.delete('/api/manual_product/:ean', requireUser, (req, res) => {
  const ean = String(req.params.ean);
  const mio = db.prepare(
    'SELECT store_id FROM manual_products WHERE ean = ? AND owner_id = ?')
    .get(ean, req.user.id);
  if (!mio) return res.status(404).json({ error: 'No es un producto manual tuyo' });

  try {
    db.transaction(() => {
      db.prepare('DELETE FROM manual_products WHERE ean = ? AND owner_id = ?')
        .run(ean, req.user.id);
      // Si nadie más lo tiene como manual, se borra de las tablas compartidas.
      const otros = db.prepare('SELECT 1 FROM manual_products WHERE ean = ? LIMIT 1')
        .get(ean);
      db.prepare('DELETE FROM store_prices WHERE ean = ? AND store_id = ?')
        .run(ean, mio.store_id);
      if (!otros) {
        db.prepare('DELETE FROM products WHERE ean = ?').run(ean);
        db.prepare('DELETE FROM price_history WHERE ean = ?').run(ean);
        db.prepare('DELETE FROM watchlist WHERE ean = ?').run(ean);
        db.prepare('DELETE FROM notificaciones WHERE ean = ?').run(ean);
      }
    })();
    res.json({ success: true });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Configuración: borrar TODOS los manuales del usuario. La página pide
// confirmación escribiendo el número, así que esto no se dispara por error.
app.delete('/api/manual_product', requireUser, (req, res) => {
  try {
    const mios = db.prepare(
      'SELECT ean, store_id FROM manual_products WHERE owner_id = ?').all(req.user.id);
    db.transaction(() => {
      for (const m of mios) {
        db.prepare('DELETE FROM manual_products WHERE ean = ? AND owner_id = ?')
          .run(m.ean, req.user.id);
        const otros = db.prepare('SELECT 1 FROM manual_products WHERE ean = ? LIMIT 1')
          .get(m.ean);
        db.prepare('DELETE FROM store_prices WHERE ean = ? AND store_id = ?')
          .run(m.ean, m.store_id);
        if (!otros) {
          db.prepare('DELETE FROM products WHERE ean = ?').run(m.ean);
          db.prepare('DELETE FROM price_history WHERE ean = ?').run(m.ean);
          db.prepare('DELETE FROM watchlist WHERE ean = ?').run(m.ean);
          db.prepare('DELETE FROM notificaciones WHERE ean = ?').run(m.ean);
        }
      }
    })();
    res.json({ success: true, borrados: mios.length });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// ---------------- LOCALES PROPIOS (paso 8) ----------------
// Un local que no es uno de los 5 supers: una dietetica, la feria, un chino.
// Se registra en `stores` (para que sea una columna mas en la comparacion) y en
// `locations` (para saber de quien es y si su dueno lo quiere ver).

const COLORES_LOCAL = ['#8e44ad', '#16a085', '#d35400', '#2c3e50', '#c0392b',
                       '#27ae60', '#2980b9', '#7f8c8d'];

function leerLocal(body) {
  const nombre = String(body.nombre || '').trim();
  if (!nombre) return { error: 'Falta el nombre del local' };
  if (nombre.length > 60) return { error: 'El nombre es demasiado largo' };
  let color = String(body.color || '').trim();
  if (!/^#[0-9a-fA-F]{6}$/.test(color)) color = '';
  // El dueño no puede tener dos locales con el mismo nombre.
  return { nombre, color, en_compra: body.en_compra === false ? 0 : 1 };
}

app.get('/api/location', requireUser, (req, res) => {
  const rows = db.prepare(`
    SELECT id, nombre, color, en_compra, created_at
    FROM locations WHERE owner_id = ? ORDER BY nombre COLLATE NOCASE
  `).all(req.user.id);
  res.json({
    locales: rows.map(r => ({
      id: r.id, nombre: r.nombre, color: r.color || '#7f8c8d',
      en_compra: !!r.en_compra, created_at: r.created_at,
    })),
  });
});

app.post('/api/location', requireUser, (req, res) => {
  const d = leerLocal(req.body);
  if (d.error) return res.status(400).json({ error: d.error });

  const repetido = db.prepare(
    'SELECT 1 FROM locations WHERE owner_id = ? AND nombre = ? COLLATE NOCASE')
    .get(req.user.id, d.nombre);
  if (repetido) return res.status(409).json({ error: 'Ya tenés un local con ese nombre' });

  try {
    const ts = now();
    // Id propio, prefijado, para no chocar nunca con un super de verdad.
    const id = 'loc_' + req.user.id + '_' +
      Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    const color = d.color || COLORES_LOCAL[
      db.prepare('SELECT COUNT(*) c FROM locations WHERE owner_id = ?')
        .get(req.user.id).c % COLORES_LOCAL.length];

    db.transaction(() => {
      db.prepare(`
        INSERT INTO stores (id, nombre, color, orden, activo)
        VALUES (?, ?, ?, 1000, 1)
      `).run(id, d.nombre, color);
      db.prepare(`
        INSERT INTO locations (id, owner_id, nombre, color, en_compra, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
      `).run(id, req.user.id, d.nombre, color, d.en_compra, ts);
    })();

    res.json({ success: true, id, nombre: d.nombre, color, en_compra: !!d.en_compra });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

app.put('/api/location/:id', requireUser, (req, res) => {
  const id = String(req.params.id);
  const mio = db.prepare('SELECT id FROM locations WHERE id = ? AND owner_id = ?')
    .get(id, req.user.id);
  if (!mio) return res.status(404).json({ error: 'Ese local no es tuyo' });

  const d = leerLocal(req.body);
  if (d.error) return res.status(400).json({ error: d.error });

  const repetido = db.prepare(
    'SELECT 1 FROM locations WHERE owner_id = ? AND nombre = ? COLLATE NOCASE AND id != ?')
    .get(req.user.id, d.nombre, id);
  if (repetido) return res.status(409).json({ error: 'Ya tenés un local con ese nombre' });

  try {
    db.transaction(() => {
      const actual = db.prepare('SELECT color FROM locations WHERE id = ?').get(id);
      const color = d.color || actual.color || '#7f8c8d';
      db.prepare('UPDATE locations SET nombre = ?, color = ?, en_compra = ? WHERE id = ?')
        .run(d.nombre, color, d.en_compra, id);
      // El nombre y el color de la columna salen de `stores`.
      db.prepare('UPDATE stores SET nombre = ?, color = ? WHERE id = ?')
        .run(d.nombre, color, id);
    })();
    res.json({ success: true });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Borrar un local: se lleva sus precios. Las filas de `stores` y de
// `store_prices` que ya no correspondan a ningun local DEL USUARIO se limpian.
app.delete('/api/location/:id', requireUser, (req, res) => {
  const id = String(req.params.id);
  const mio = db.prepare('SELECT id FROM locations WHERE id = ? AND owner_id = ?')
    .get(id, req.user.id);
  if (!mio) return res.status(404).json({ error: 'Ese local no es tuyo' });

  try {
    db.transaction(() => {
      db.prepare('DELETE FROM manual_products WHERE store_id = ? AND owner_id = ?')
        .run(id, req.user.id);
      db.prepare('DELETE FROM store_prices WHERE store_id = ?').run(id);
      db.prepare('DELETE FROM price_history WHERE store_id = ?').run(id);
      db.prepare('DELETE FROM locations WHERE id = ?').run(id);
      db.prepare('DELETE FROM stores WHERE id = ?').run(id);
    })();
    res.json({ success: true });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// ---------------- CONFIGURACION DE MANUALES (3 switches) ----------------
// Ocultar NO borra: los manuales siguen guardados y vuelven al prenderlo.

function configManual(userId) {
  const c = db.prepare(
    'SELECT en_rankings, en_comparaciones, ocultos FROM manual_config WHERE owner_id = ?')
    .get(userId);
  return {
    en_rankings: c ? !!c.en_rankings : true,
    en_comparaciones: c ? !!c.en_comparaciones : true,
    ocultos: c ? !!c.ocultos : false,
  };
}

app.get('/api/manual_config', requireUser, (req, res) => {
  res.json(configManual(req.user.id));
});

app.put('/api/manual_config', requireUser, (req, res) => {
  const actual = configManual(req.user.id);
  const siguiente = {
    en_rankings: req.body.en_rankings === undefined
      ? actual.en_rankings : !!req.body.en_rankings,
    en_comparaciones: req.body.en_comparaciones === undefined
      ? actual.en_comparaciones : !!req.body.en_comparaciones,
    ocultos: req.body.ocultos === undefined ? actual.ocultos : !!req.body.ocultos,
  };
  try {
    db.prepare(`
      INSERT INTO manual_config
        (owner_id, en_rankings, en_comparaciones, ocultos, updated_at)
      VALUES (?, ?, ?, ?, ?)
      ON CONFLICT(owner_id) DO UPDATE SET
        en_rankings=excluded.en_rankings,
        en_comparaciones=excluded.en_comparaciones,
        ocultos=excluded.ocultos, updated_at=excluded.updated_at
    `).run(req.user.id, +siguiente.en_rankings, +siguiente.en_comparaciones,
           +siguiente.ocultos, now());
    res.json({ success: true, ...siguiente });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

app.get('/api/categories', (req, res) => {
  // Las categorias se calculan recorriendo 46.750 filas de `cats` (texto JSON)
  // y parseandolas una por una: 1,6 s cada vez que se abre la pagina.
  // Los datos no cambian entre actualizaciones, asi que se cachea con el mismo
  // sello que el resto. Se recalcula solo cuando cambia la base.
  const sello = selloDeLaBase();
  if (cacheCategorias.sello !== sello) {
    if (HAS_CATS_ROOT) {
      const rows = db.prepare(
        "SELECT cats_root, COUNT(*) c FROM products WHERE cats_root IS NOT NULL AND cats_root != '' GROUP BY cats_root"
      ).all();
      cacheCategorias = {
        sello,
        lista: rows.map(r => [r.cats_root, r.c]).sort((a, b) => b[1] - a[1]),
      };
      return res.json(cacheCategorias.lista);
    }
    const rows = db.prepare(
      "SELECT cats FROM products WHERE cats IS NOT NULL AND cats != '[]'").all();
    const counts = {};
    for (const r of rows) {
      try {
        const cats = JSON.parse(r.cats);
        const top = (cats[cats.length - 1] || '').replace(/^\/|\/$/g, '').split('/')[0];
        if (top) counts[top] = (counts[top] || 0) + 1;
      } catch (e) { /* una fila rota no rompe el listado */ }
    }
    cacheCategorias = {
      sello,
      lista: Object.entries(counts).sort((a, b) => b[1] - a[1]),
    };
  }
  res.json(cacheCategorias.lista);
});

app.get('/api/products', apiLimiter, usuarioOpcional, (req, res) => {
  const q = (req.query.q || '').trim();
  const cat = (req.query.cat || '').trim();
  const winner = req.query.winner || '';
  const audit = req.query.quarantine === '1';
  const userId = req.user ? req.user.id : null;
  // Supers a tener en cuenta (checkboxes de la leyenda) y modo de promos.
  // Sin `supers` se usan TODOS los activos. Antes, las vistas que dependen de
  // supers (exclusivos, diferencias, empates) devolvian 0 filas si faltaba.
  const pedidos = (req.query.supers || '').split(',').map(s => s.trim()).filter(Boolean);
  const supersPedidos = pedidos.length ? pedidos : SUPERS(userId).map(s => s.id);
  const modoPromos = ['sin', 'promos', 'off'].includes(req.query.promos) ? req.query.promos : 'off';
  const eans = req.query.eans ? req.query.eans.split(',') : null;
  const limit = Math.min(parseInt(req.query.limit) || 50, 200);
  const offset = parseInt(req.query.offset) || 0;
  const soloSuper = (req.query.solo_super || '').trim();

  // 🔥 Si viene una lista de EANs (Watchlist), los buscamos a todos sin límite
  if (eans && eans.length > 0) {
    const ph = eans.map(() => '?').join(',');
    const rows = db.prepare(`
      SELECT ean, name, brand, cats, quarantine_reason, updated_at${HAS_IMAGE_URL ? ', image_url' : ''}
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
    // La base nueva (portable) reproduce el contrato del adaptador JSON, que
    // muestra tambien los productos marcados en cuarentena. La DB historica de
    // la PC mantiene su filtro de siempre.
    if (!HAS_IMAGE_URL) where.push('p.quarantine = 0');
    // Los productos que entraron sin nombre se guardan igual (con su EAN) pero
    // no se muestran: la fila de la pagina no tiene como identificarse.
    where.push("p.name != 'Sin nombre'");
    // Solo productos que tienen stock en al menos un super.
    where.push(`EXISTS (SELECT 1 FROM store_prices sp
                        WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price IS NOT NULL)`);
    // SWITCH "Ocultar todo" (paso 8): los manuales desaparecen de TODA la
    // visualizacion (rankings, comparaciones, diferencias). No se borra nada:
    // es solo una condicion en la consulta, y al apagarlo vuelven.
    //
    // Se ocultan los manuales DE ESTE USUARIO cuyos precios apuntan a un super
    // de los 5. Los precios en un local propio no se ocultan: ese local lo creo
    // el usuario y su columna solo existe por esos precios.
    if (userId && configManual(userId).ocultos) {
      where.push(`NOT EXISTS (SELECT 1 FROM manual_products mm
                  WHERE mm.ean = p.ean AND mm.owner_id = @yo
                    AND mm.store_id NOT LIKE 'loc\\_%' ESCAPE '\\')`);
      params.yo = userId;
    }
    // SWITCH "Mostrar en comparaciones" (paso 8): al apagarlo, los precios
    // manuales del usuario no cuentan para comparar precios entre supers.
    //
    // Solo hace falta para los manuales que apuntan a un super de los 5 (el
    // producto inventado cargado en VEA, por ejemplo). Los precios de un local
    // propio NO se filtran: esa columna existe justamente por ellos y apagarla
    // la dejaria vacia sin decir por que.
    if (userId && !configManual(userId).en_comparaciones) {
      params.sinManuales = userId;
    }
  }

  let totalBusqueda = 0;
  let pedidosBusqueda = 0;
  if (q) {
    // Se piden TODOS los EANs que coinciden (sin ventana). El motor ya los tiene
    // en memoria, asi que no cortar no cuesta nada, y el `total` sale bien.
    //
    // Antes se pedia `offset + limit + 50` y el total se contaba sobre esa
    // ventana: con `fideos`, limit=3 decia total=38, limit=50 decia 73 y
    // limit=200 decia 181. El mismo producto, tres totales distintos, y la
    // paginacion se caia.
    // El limite de 6000 es solo para que un `IN (...)` gigante no reviente
    // SQLite (el tope de parametros es ~32.000).
    const pedidos = 6000;
    pedidosBusqueda = pedidos;
    const res = buscarNivel0(q, pedidos);
    if (res === null) {
      // Consulta vacia de palabras utiles: LIKE simple sobre el texto crudo.
      where.push('(p.name LIKE @q OR p.brand LIKE @q)');
      params.q = `%${q}%`;
    } else if (res.eans.length === 0) {
      where.push('0');
    } else {
      totalBusqueda = res.total;
      const ids = res.eans;
      const ph = ids.map((_, i) => `@id${i}`).join(',');
      ids.forEach((e, i) => { params[`id${i}`] = e; });
      where.push(`p.ean IN (${ph})`);
      const posiciones = ids.map((e, i) => `WHEN @id${i} THEN ${i}`).join(' ');
      params.ordenBusqueda = `(CASE p.ean ${posiciones} ELSE ${ids.length} END)`;
    }
  }
  if (cat) {
    if (HAS_CATS_ROOT) { where.push('p.cats_root = @cat'); params.cat = cat; }
    else { where.push('p.cats LIKE @cat'); params.cat = `%${cat}%`; }
  }

  // Solo los supers tildados cuentan para "tiene stock" y para el ganador.
  // `phSupTildados` se usa tambien mas abajo, en "Sin promos".
  const phSupTildados = supersPedidos.length
    ? supersPedidos.map((_, i) => `@sp${i}`).join(',')
    : '';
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

  // ---- "Sin promos" ----
  // El modo existia en la pagina desde siempre pero el servidor solo entendia
  // 'promos': con 'sin' caia al else y NO HACIA NADA (el boton parecia roto).
  //
  // Que significa: OCULTAR los productos que tienen descuento en algun super
  // tildado. Queda solo lo que esta a precio de lista, para ver que precio hay
  // cuando no corre ninguna oferta.
  //
  // (La primera version mostraba el precio de lista en vez de filtrar: al
  // usuario eso no le servia, el boton dice "sin promos" y espera que las
  // promos desaparezcan de la lista.)
  const sinPromos = modoPromos === 'sin';
  if (sinPromos) {
    // `ph` son los placeholders de los supers tildados, ya armados arriba.
    const filtroSupDto = phSupTildados ? `AND sp.store_id IN (${phSupTildados})` : '';
    where.push(`NOT EXISTS (SELECT 1 FROM store_prices sp
                            WHERE sp.ean = p.ean AND sp.available = 1
                              AND sp.discount IS NOT NULL AND sp.discount != ''
                              ${filtroSupDto})`);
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
  const caidaSuper = String(req.query.caida_super || '').trim();

  // Placeholders de los supers tildados, para todas las consultas de abajo.
  const phSup = supersPedidos.length
    ? supersPedidos.map((_, i) => `@sp${i}`).join(',')
    : '';

  // Precios por producto, agregados UNA SOLA VEZ.
  //
  // Antes `minP`, `maxP` y `nSup` eran SUBCONSULTAS CORRELACIONADAS: se
  // ejecutaban una vez por cada producto de la tabla (59.380) y otra vez en el
  // ORDER BY. Medido: el SELECT de 50 filas tardaba 514 ms.
  //
  // Con esta CTE el agregado se hace una vez sobre las 98.441 filas de
  // store_prices y despues se cruza por ean: 148 ms, mismos resultados y el
  // mismo orden (verificado comparando la lista de EANs).
  //
  // `csp` es el alias de la CTE en las expresiones de abajo.
  const filtroSupCte = phSup ? `AND sp.store_id IN (${phSup})` : '';
  // Con `en_comparaciones` apagado, los precios manuales del usuario no entran
  // en la comparacion: ni cuentan como super distinto, ni fijan el precio
  // minimo/maximo, ni ganan. Es una condicion mas, no se borra nada.
  const sinManualCte = params.sinManuales
    ? `AND NOT EXISTS (SELECT 1 FROM manual_products mm
                       WHERE mm.ean = sp.ean AND mm.store_id = sp.store_id
                         AND mm.owner_id = @sinManuales)`
    : '';
  const ctePrecios = `WITH precio AS (
      SELECT sp.ean AS c_ean,
             MIN(sp.price) AS mn,
             MAX(sp.price) AS mx,
             COUNT(DISTINCT sp.store_id) AS ns
      FROM store_prices sp
      WHERE sp.available = 1 AND sp.price IS NOT NULL ${filtroSupCte}
      ${sinManualCte}
      GROUP BY sp.ean
    )`;
  // El JOIN con la CTE. LEFT para que la vista de cuarentena (que puede no
  // tener precio) no pierda filas; `pr.mn` nulo se maneja igual que antes.
  const joinPrecio = `LEFT JOIN precio pr ON pr.c_ean = p.ean`;
  // `minP`, `maxP` y `nSup` leen de la CTE precio, que ya viene agregada.
  // Se usan corchetes y no subconsultas para no perder el JOIN: cada uno es una
  // referencia a la columna en fila de la CTE (LEFT JOIN mas abajo).
  const minP = `pr.mn`;
  const maxP = `pr.mx`;
  const nSup = `pr.ns`;
  // diferencia = 1 - (barato/caro). 0 si hay un solo super.
  const difExpr = `CASE WHEN ${minP} > 0 AND ${maxP} > ${minP}
                        THEN 1.0 - (${minP} * 1.0 / ${maxP}) ELSE 0 END`;

  const nombreOrden = HAS_IMAGE_URL ? 'p.rowid ASC' : 'p.name ASC';
  let orden = nombreOrden;

  // ---- Caidas de precio ----
  // El precio de HOY contra el MAXIMO de los ultimos N dias. Es informativo:
  // no entra en el calculo del ahorro del carrito.
  //   caida = 1 - (hoy / maximo)   > 0 significa que bajo
  let caidaExpr = '0';
  let extraFrom = '';
  if (vista === 'caida') {
    const dias = Math.max(1, Math.min(365, parseInt(req.query.dias) || 30));
    params.diasAtras = dias;
    params.hoy = new Date().toISOString().slice(0, 10);
    if (caidaSuper) params.caidaSuper = caidaSuper;
    if (HAS_PRODUCT_CAIDAS) {
      // DB local nueva: caidas ya calculadas en el snapshot para cada ventana
      // y super. Evita traer millones de filas de price_history al portable.
      params.diasCaida = dias;
      const filtroCaidaTabla = caidaSuper
        ? `AND pc.store_id = @caidaSuper`
        : (phSup ? `AND pc.store_id IN (${phSup})` : '');
      extraFrom = `LEFT JOIN product_caidas pc
        ON pc.ean = p.ean AND pc.dias = @diasCaida ${filtroCaidaTabla}`;
      caidaExpr = `MAX(CASE WHEN pc.caida > 0 THEN pc.caida ELSE 0 END)`;
    } else {
    const filtroSupHistCaida = caidaSuper
      ? `AND ph.store_id = @caidaSuper`
      : (phSup ? `AND ph.store_id IN (${phSup})` : '');
    const filtroCaidaActual = caidaSuper ? `AND spc.store_id = @caidaSuper` : '';
    // De donde a donde se busca el MAXIMO.
    //
    // El rango de `dias` es "hace cuantos dias atras miro". Con `-30 days` a
    // hoy entran 31 dias de calendario, que esta bien para rangos largos.
    //
    // CON 1 DIA HAY QUE HACER OTRA COSA: `-1 days` a hoy trae AYER y HOY, y
    // como el maximo incluiria el propio precio de hoy, la caida de "1 dia"
    // daria siempre 0. Para 1 dia la comparacion es HOY CONTRA AYER y nada
    // mas: el maximo se busca SOLO en el dia de ayer.
    const desde = dias <= 1
      ? `date(@hoy, '-1 day')`
      : `date(@hoy, '-' || @diasAtras || ' days')`;
    const hasta = dias <= 1
      ? `date(@hoy, '-1 day')`
      : `@hoy`;
    // La caida se mide POR SUPER: el precio de hoy de cada cadena contra el
    // maximo de ESA MISMA cadena en la ventana. La caida del producto es la
    // mayor de sus supers.
    //
    // Antes el maximo se tomaba entre todos los supers y el precio de hoy era
    // el minimo de todos: el Vaso Valencia daba 91% de caida solo porque
    // Carrefour lo tenia una vez a $59.744 contra los $5.093 de Jumbo.
    // Comparar supers distintos no mide una caida, mide una diferencia.
    //
    // RENDIMIENTO: la version con subconsulta correlacionada por producto
    // tardaba 11,7 s (medido). Con estos dos JOIN agregados tarda ~0,5 s: el
    // historico se resume UNA vez y se cruza, en vez de consultarse por fila.
    extraFrom = `
      JOIN (
        SELECT ph.ean AS h_ean, ph.store_id AS h_store, MAX(ph.price) AS maxp
        FROM price_history ph
        WHERE ph.available = 1
          AND ph.date >= ${desde}
          AND ph.date <= ${hasta} ${filtroSupHistCaida}
        GROUP BY ph.ean, ph.store_id
      ) hg ON hg.h_ean = p.ean
      JOIN store_prices spc ON spc.ean = p.ean AND spc.store_id = hg.h_store
        AND spc.available = 1 AND spc.price IS NOT NULL AND spc.price > 0 ${filtroCaidaActual}`;
    caidaExpr = `MAX(CASE WHEN hg.maxp > spc.price
                          THEN 1.0 - (spc.price * 1.0 / hg.maxp) ELSE 0 END)`;
    }
  }

  // ---- Filtros de la vista ----
  // CON BUSQUEDA NO SE APLICAN. El usuario tipeo algo concreto: devolverle
  // menos de lo que existe es el bug. Antes, buscar "queso untable" daba 26
  // filas habiendo 41 con stock, porque la vista por defecto ("diff") exige
  // `nSup >= 2` y los que se venden en un solo super quedaban afuera.
  // Vacio el buscador y ahi si vuelven los filtros de la pestana elegida.
  if (!q) {
    if (vista === 'caida') {
      const umbral = Math.max(0, parseFloat(req.query.mincaida) || 0) / 100;
      // El filtro va en HAVING y no en WHERE: `caida` es un agregado (MAX) y
      // SQLite no permite usarlo en WHERE. En HAVING si vale el alias.
      if (umbral > 0) {
        where.push(`1=1`);
        params.minCaida = umbral;
      }
      orden = `caida DESC, ${nombreOrden}`;
    } else if (vista === 'tie') {
      where.push(`${nSup} >= 2`);
      where.push(`(SELECT COUNT(*) FROM store_prices sp
                   WHERE sp.ean = p.ean AND sp.available = 1 AND sp.price = ${minP} ${filtroSupCte}) >= 2`);
      if (HAS_IMAGE_URL) where.push(`${minP} = ${maxP}`);
    } else if (vista === 'excl') {
      // "Exclusivo" = el producto esta en UN SOLO super DE TODOS, no en uno
      // solo de los tildados. Antes se usaba `nSup`, que cuenta unicamente los
      // supers tildados (`filtroSupSp`): con solo VEA tildado, "1 super" queria
      // decir "esta en VEA" y pasaban 56 de 60 productos que tambien estaban en
      // COTO, Jumbo, Carrefour y Atomo.
      // Con los cinco tildados funcionaba por casualidad, porque ahi "1 de los
      // cinco" y "1 en total" dan lo mismo.
      // Dos condiciones:
      //   1. tiene stock en alguno de los tildados (si no, no es exclusivo DE
      //      los que elegiste, es invisible para esta vista);
      //   2. tiene stock en UN SOLO super contando TODOS los activos.
      const nSupTotal = `(SELECT COUNT(DISTINCT sp.store_id) FROM store_prices sp
                          WHERE sp.ean = p.ean AND sp.available = 1
                            AND sp.price IS NOT NULL)`;
      if (HAS_IMAGE_URL) {
        // Paridad con el adaptador JSON del portable: exclusivo entre los
        // supermercados tildados (nSup es la cantidad activa).
        where.push(`${nSup} = 1`);
      } else {
        where.push(phSup
          ? `EXISTS (SELECT 1 FROM store_prices sp
                     WHERE sp.ean = p.ean AND sp.available = 1
                       AND sp.price IS NOT NULL AND sp.store_id IN (${phSup}))
             AND ${nSupTotal} = 1`
          : `${nSupTotal} = 1`);
      }
      if (soloSuper) {
        if (supersPedidos.indexOf(soloSuper) === -1) {
          where.push('0');
        } else {
          where.push(`EXISTS (SELECT 1 FROM store_prices sps
                       WHERE sps.ean = p.ean AND sps.store_id = @soloSuper
                         AND sps.available = 1 AND sps.price IS NOT NULL AND sps.price > 0)`);
          params.soloSuper = soloSuper;
        }
      }
    } else {
      const minDif = Math.max(0, parseFloat(req.query.mindif) || 0) / 100;
      where.push(`${nSup} >= 2`);
      if (HAS_IMAGE_URL) where.push(`${maxP} > ${minP}`);
      if (minDif > 0) {
        where.push(`${difExpr} >= @minDif`);
        params.minDif = minDif;
      }
      orden = `${difExpr} DESC, ${nombreOrden}`;
    }
  } else if (vista === 'caida') {
    // Con busqueda, "caidas" solo ORDENA: el usuario busca un producto, no
    // quiere perder los que no bajaron de precio. Por eso no se filtra.
    orden = `${caidaExpr} DESC, ${nombreOrden}`;
  }

  // Con busqueda, la relevancia manda: los que mejor coinciden van primero.
  // Debajo se respeta el orden que pida la vista (diferencias, caidas, etc.),
  // asi una busqueda no rompe el criterio de la pestana elegida.
  let ordenFinal = orden;
  if (params.ordenBusqueda) {
    ordenFinal = `${params.ordenBusqueda} ASC, ${orden}`;
  }

  const whereSql = where.length ? 'WHERE ' + where.join(' AND ') : '';
  // El COUNT se hace sobre la ventana de EANs que se le paso al IN. Si la
  // ventana alcanzo (el motor no tuvo que recortar), este es el total real y
  // la paginacion funciona. Si recorto, lo que sobra no se puede contar sin
  // rearmar el IN, y se avisa con `truncado`.
  // `groupBy` solo existe en la vista de caidas: ahi el JOIN trae una fila por
  // (producto, super) y hay que colapsarla con MAX() a una por producto.
  // Con GROUP BY, `MAX()` no se puede repetir en WHERE ni en ORDER BY (SQLite
  // tira "misuse of aggregate"): esas clausulas usan el ALIAS `caida`.
  const groupBy = vista === 'caida' ? 'GROUP BY p.ean' : '';
  // En caidas, filtrar por `caida > 0` y por el umbral va en HAVING (es un
  // agregado). Sin GROUP BY, HAVING en SQLite se comporta como WHERE.
  const having = [];
  if (vista === 'caida') {
    having.push('caida > 0');
    if (params.minCaida != null) having.push('caida >= @minCaida');
  }
  const havingSql = having.length ? 'HAVING ' + having.join(' AND ') : '';
  // ---- COUNT con cache ----
  // El COUNT es lo mas caro del endpoint: recorre los 59.380 productos con un
  // EXISTS por fila (medido: 191-225 ms, contra 2 ms de traer las 50 filas).
  // Y la pagina lo pide en CADA cambio de filtro o de busqueda.
  //
  // Se cachea por la combinacion exacta de filtros. Los datos cambian una vez
  // por dia (la actualizacion de las 08:00), asi que el sello es la fecha de
  // updated_at: si la base no cambio, el numero tampoco.
  //
  // SOLO se cachea el total: las filas nunca salen de cache, asi que un dato
  // desactualizado en la tabla es imposible.
  const claveConteo = JSON.stringify(
    where.filter(w => !w.startsWith('(CASE')) // el orden no afecta el conteo
  ) + '|' + JSON.stringify(
    Object.entries(params).filter(([k]) => !k.startsWith('id') && k !== 'ordenBusqueda')
  ) + '|' + extraFrom + '|' + groupBy + '|' + havingSql + '|' + selloDeLaBase();

  let total;
  if (cacheConteo.has(claveConteo)) {
    total = cacheConteo.get(claveConteo);
    conteoCacheado++;
  } else {
    const t0 = Date.now();
    total = db.prepare(
      `${ctePrecios} SELECT COUNT(*) c FROM (
         SELECT p.ean${vista === 'caida' ? `, ${caidaExpr} AS caida` : ''}
         FROM products p ${joinPrecio} ${extraFrom} ${whereSql} ${groupBy} ${havingSql}
       )`).get(params).c;
    tiemposConteo.push(Date.now() - t0);
    // Se guarda con tope: el cache no puede crecer sin limite si alguien
    // escribe 10.000 busquedas distintas.
    if (cacheConteo.size > 500) cacheConteo.clear();
    cacheConteo.set(claveConteo, total);
  }
  if (req.query.diag === '1') {
    const ms = tiemposConteo.slice(-1)[0] || 0;
    return res.json({
      diag: {
        total, conteoCacheado,
        consultas: tiemposConteo.length,
        ultimoMs: ms,
        promedioMs: tiemposConteo.length
          ? Math.round(tiemposConteo.reduce((a, b) => a + b, 0) / tiemposConteo.length)
          : 0,
        cacheSize: cacheConteo.size,
        clave: claveConteo.slice(0, 200),
      },
    });
  }
  const truncado = totalBusqueda > 0 && totalBusqueda >= pedidosBusqueda;
  const rows = db.prepare(`
    ${ctePrecios}
    SELECT p.ean, p.name, p.brand, p.cats, p.quarantine_reason, p.updated_at${HAS_IMAGE_URL ? ', p.image_url' : ''},
           ${difExpr} AS dif, ${caidaExpr} AS caida
    FROM products p ${joinPrecio} ${extraFrom} ${whereSql} ${groupBy} ${havingSql}
    ORDER BY ${ordenFinal}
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

// Variacion: el precio de HOY contra el de AYER. Informativo, fuera del ahorro.
//
// Dos recaudos, porque el historial guarda el precio CON la promo aplicada:
//
//  1. Solo DIAS CONSECUTIVOS. Si hay un hueco (el producto no se vio un dia),
//     no hay con que comparar. Antes se buscaba "el primer precio distinto
//     hacia atras" y se comparaba contra eso.
//  2. Se ignoran los saltos que son cambio de PROMO y no de precio. El Vaso
//     Valencia valia $6.790 de lista y estaba a $5.092,50 con un 4x3: las
//     corridas de los dias 4, 5 y 6 trajeron el precio de lista y la del 7 el
//     de la promo, asi que el historial muestra un -25% que NUNCA fue una
//     caida de precio. Se compara el precio de hoy contra ayer contando que
//     un cambio de promo no es una variacion.
const variaciones = {};
if (rows.length) {
  const ph = rows.map(() => '?').join(',');
  const hist = db.prepare(`
    SELECT ean, date, MIN(price) AS price FROM price_history
    WHERE available = 1 AND price IS NOT NULL AND ean IN (${ph})
    GROUP BY ean, date ORDER BY ean, date DESC
  `).all(...rows.map(r => r.ean));
  // Descuento CONDICIONAL por producto. Solo esos saltos del historial pueden
  // ser el efecto de la promo y no un cambio de precio: el Vaso Valencia fue
  // $6.790 (lista) los dias 4-6 y $5.092,50 (4x3) el 7, y el historial lo
  // muestra como un -25% que nunca existio. Un "-30%Dto" directo tambien
  // mueve el precio, pero ahi el usuario ya ve el descuento en la fila y la
  // variacion sigue siendo informativa.
  const conCondicional = new Set();
  for (const r of rows) {
    const t = db.prepare(
      "SELECT discount FROM store_prices WHERE ean = ? AND discount IS NOT NULL "
      + "AND discount != ''").all(r.ean);
    if (t.some(x => /x\d+$|\d+\s*2da$|pagos?\s|segunda/i.test(x.discount))) {
      conCondicional.add(r.ean);
    }
  }
  const porEan = {};
  for (const h of hist) (porEan[h.ean] = porEan[h.ean] || []).push(h);

  const dia = (iso) => Date.parse(iso + 'T00:00:00Z');
  const UN_DIA = 24 * 60 * 60 * 1000;

  for (const ean of Object.keys(porEan)) {
    // Con una promo condicional vigente (4x3, 2da unidad), el salto del
    // historial puede ser el descuento entrando o saliendo: no es un cambio
    // de precio y no se informa como variacion.
    if (conCondicional.has(ean)) continue;
    const serie = porEan[ean];          // de mas nueva a mas vieja
    if (serie.length < 2) continue;
    const hoy = serie[0];
    const ayer = serie[1];
    if (dia(hoy.date) - dia(ayer.date) > UN_DIA) continue;
    if (!ayer.price) continue;
    const v = ((hoy.price - ayer.price) / ayer.price) * 100;
    const r = Math.round(v * 10) / 10;
    if (r === 0) continue;
    variaciones[ean] = r;
  }
}

  const precios = preciosDe(rows.map(r => r.ean), params.sinManuales);
  const revisados = revisarEans(rows.map(r => r.ean));
  res.json({
    total,
    supers: supersPedidos,
    modo_promos: modoPromos,
    // Ya no hace falta para el total (el COUNT es el de la ventana, que ahora
    // siempre alcanza), pero queda para diagnosticar busquedas enormes.
    truncado,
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

// Precio unitario que se paga en un super, con el descuento directo ya
// aplicado. `null` si ese super no lo tiene con stock y precio.
//
// OJO: `store_prices.price` YA VIENE CON EL DESCUENTO APLICADO en todos los
// supers. Lo verifica el pipeline:
//   VEA   guarda `price_final` (no `price`), que es el precio con la promo.
//   COTO  guarda `price` con el descuento ya aplicado.
//   Jumbo guarda `price_final`.
//   Carrefour el precio que muestra la web ya es el final.
// Restarle otra vez el % de `discount` descontaba DOS VECES: el Multimax de
// VEA ($300 con `-70%`) se calculaba a $90, y lo mismo pasaba en las 17.365
// filas que tienen descuento. El precio que se paga es `price`, punto.
//
// El descuento igual se informa, pero calculado AL REVES: sabiendo el final y
// el porcentaje, el de lista es final / (1 - pct) y el ahorro final * pct/(1-pct).
function precioEnSuper(ean, sid) {
  const fila = db.prepare(
    "SELECT price, available, discount FROM store_prices "
    + "WHERE ean = ? AND store_id = ? AND price IS NOT NULL").get(ean, sid);
  if (!fila || fila.available !== 1 || !fila.price) return null;
  const pct = fraccionDescuento(fila.discount);
  const precio = Math.round(fila.price * 100) / 100;
  // Ahorro por descuento = lo que costaria sin promo menos lo que sale.
  const lista = pct > 0 && pct < 1 ? precio / (1 - pct) : precio;
  return {
    precio,
    lista: Math.round(lista * 100) / 100,
    dto: Math.round((lista - precio) * 100) / 100,
    texto_dto: fila.discount || null,
    pct,
  };
}

// Detalle de UN producto del carrito.
//
// Este es el calculo que el usuario pidio y el que antes faltaba: cada producto
// se compara contra el super MAS CARO que lo tenga disponible, no contra otro
// super que tenga el carrito entero.
//
// Por que el calculo viejo daba 0: `costoPorSuper` pedia un super que tuviera
// TODOS los productos del carrito. Con dos productos que no comparten ninguna
// cadena (Maquina Venus solo en Atomo/COTO, Limpiador Multimax solo en VEA/COTO,
// y en este caso COTO estaba carisimo), no habia DOS supers completos, asi que
// la diferencia daba 0 y el carrito decia "cuesta lo mismo en todos".
function detalleProducto(ean, cantidad, supersDeCompra, superElegido) {
  const cant = Math.max(1, parseInt(cantidad) || 1);
  const ids = SUPERS().map(s => s.id);

  // Opciones reales: cada super donde hoy se puede comprar.
  const opciones = [];
  for (const sid of ids) {
    const p = precioEnSuper(ean, sid);
    if (p) opciones.push({ sid, ...p });
  }
  if (!opciones.length) {
    return { ean, cantidad: cant, sin_datos: true, opciones: [],
             ahorro: 0, ahorro_dto: 0, unidad_compra: null,
             unidad_barata: null, unidad_cara: null };
  }

  // Donde COMPRAR: el super mas barato que este entre los tildados en la
  // pagina. Si ninguno tildado lo tiene, se usa el mas barato de todos para
  // poder mostrar algo, pero se avisa con `fuera_de_seleccion`.
  //
  // Si el producto viene en una BOLSA (superElegido: el super donde la
  // persona lo puso en el carrito), se compra EN ESE super aunque no sea el
  // mas barato. Se avisa igual cual era el mas barato (`unidad_barata`).
  const deCompra = supersDeCompra && supersDeCompra.length
    ? opciones.filter(o => supersDeCompra.includes(o.sid))
    : opciones.slice();
  const bolsa = deCompra.length ? deCompra : opciones;
  const enBolsa = superElegido
    ? opciones.find(o => o.sid === superElegido) : null;
  const compra = enBolsa || bolsa.reduce((a, b) => (b.precio < a.precio ? b : a));

  // El MAS CARO disponible: contra esto se mide el ahorro. Se excluye el super
  // donde compramos (no puede ser mas caro que si mismo).
  const otros = opciones.filter(o => o.sid !== compra.sid);
  const caro = otros.length
    ? otros.reduce((a, b) => (b.precio > a.precio ? b : a))
    : null;

  const ahorroUnit = caro ? Math.max(0, caro.precio - compra.precio) : 0;
  return {
    ean,
    cantidad: cant,
    sin_datos: false,
    fuera_de_seleccion: deCompra.length === 0,
    unidad_compra: compra.sid,
    precio_compra: compra.precio,
    unidad_barata: compra.sid,
    precio_barato: compra.precio,
    unidad_cara: caro ? caro.sid : null,
    precio_caro: caro ? caro.precio : null,
    // Ahorro del producto contra el mas caro, por la cantidad comprada.
    ahorro: Math.round(ahorroUnit * cant * 100) / 100,
    // Lo que se ahorra por el descuento de la cadena (un -70% cuenta aunque
    // no haya otro super con el producto).
    ahorro_dto: Math.round(compra.dto * cant * 100) / 100,
    dto_texto: compra.texto_dto,
    dto_pct: Math.round(compra.pct * 1000) / 10,
    // Desglose completo, para el detalle de cada fila.
    opciones: opciones.slice().sort((a, b) => a.precio - b.precio)
      .map(o => ({ sid: o.sid, precio: o.precio, lista: o.lista,
                   dto: o.dto, texto_dto: o.texto_dto })),
    _cant: cant,   // lo usa porSuper; se borra antes de responder
  };
}

// "¿En qué súper me conviene comprar esta lista?" (sección 59).
//
// Cada producto cuenta en el súper donde está y lo tiene más barato. El total
// de un súper es lo que pagarías si compraras ahí TODO lo que ese súper tiene
// de la lista. Pero un súper con 3 de 8 productos NO es comparable con uno con
// 6: sus totales no cubren lo mismo. Por eso cada uno va con `n` y `faltan`, y
// la comparación honesta es la de `reparto`, que sí cubre toda la lista.
//
// OJO CON EL ERROR QUE YA SE COMETIÓ ACÁ: la primera versión ordenaba por `n` y
// comparaba `totales[0].total` (el súper que más cubre, 6 productos) contra el
// reparto más barato (8 productos): daba que hacer paradas SALÍA MÁS CARO.
// Comparar listas distintas no mide nada.
function porSuper(detalle) {
  const conDatos = detalle.filter(d => !d.sin_datos);
  const acum = {};
  let totalLista = 0;
  for (const d of conDatos) {
    totalLista += d.precio_compra * d._cant;
    for (const o of d.opciones || []) {
      const a = acum[o.sid] = acum[o.sid] || { sid: o.sid, total: 0, n: 0 };
      a.total += o.precio * d._cant;
      a.n += 1;
    }
  }
  const totales = Object.values(acum)
    .map(a => ({ ...a, total: Math.round(a.total * 100) / 100,
                 cubre: conDatos.length ? a.n / conDatos.length : 0,
                 faltan: conDatos.length - a.n }))
    .sort((a, b) => b.n - a.n || a.total - b.total);

  // Reparto: cada producto al súper más barato donde ESTÁ. Cubre toda la lista
  // por construcción, así que es comparable contra cualquier súper que también
  // la cubra entera (o contra "comprar en el que más cubre", con la aclaración
  // de que a ese le faltarían productos).
  const reparto = {};
  for (const d of conDatos) {
    const mejor = (d.opciones || [])[0];      // ya vienen ordenadas por precio
    if (!mejor) continue;
    const r = reparto[mejor.sid] = reparto[mejor.sid]
      || { sid: mejor.sid, total: 0, n: 0, eans: [] };
    r.total += mejor.precio * d._cant;
    r.n += 1;
    r.eans.push(d.ean);
  }
  const mezcla = Object.values(reparto)
    .map(r => ({ ...r, total: Math.round(r.total * 100) / 100 }))
    .sort((a, b) => b.total - a.total);
  const totalMezcla = Math.round(
    mezcla.reduce((s, r) => s + r.total, 0) * 100) / 100;

  // El que cubre más cubre TODA la lista -> comparación directa y válida.
  const completo = totales.find(t => t.n === conDatos.length) || null;
  return {
    productos: conDatos.length,
    total_lista: Math.round(totalLista * 100) / 100,
    por_super: totales,
    // El súper donde entra todo (si existe). Es a quien hay que ir sin dudar.
    todo_en_uno: completo ? completo.sid : null,
    reparto: { paradas: mezcla.length, total: totalMezcla, supers: mezcla },
    // Sólo tiene sentido si un súper cubre la lista ENTERA; si no, es null y la
    // página no muestra el número (compararlo con uno incompleto es mentir).
    ahorro_reparto: completo
      ? Math.round((completo.total - totalMezcla) * 100) / 100 : null,
  };
}

// Ahorro del carrito. Dos montos distintos que NO se suman:
//
//   ahorro          = suma de (mas caro disponible - lo que paga) por producto.
//                     Es "cuanto mas barato compras que el peor precio".
//   ahorro_dto      = suma de lo que cada producto se ahorra por el descuento
//                     de la cadena donde se compra. YA ESTA INCLUIDO arriba,
//                     asi que se informa aparte y NO se suma.
//   ahorro_potencial= lo que gastarias de menos si compraras cada cosa en su
//                     super mas barato.
//
// El total del carrito es lo que realmente paga, con descuentos ya aplicados.
function calcularAhorro(items, supersDeCompra) {
  const detalle = [];
  let total = 0;
  let ahorro = 0;
  let ahorroDto = 0;
  let referencia = 0;
  let totalOptimo = 0;

  for (const it of items) {
    const d = detalleProducto(String(it.ean), it.cantidad, supersDeCompra, it.super);
    detalle.push(d);
    if (d.sin_datos) continue;    total += d.precio_compra * d.cantidad;
    ahorro += d.ahorro;
    ahorroDto += d.ahorro_dto;
    totalOptimo += d.precio_barato * d.cantidad;
    referencia += (d.precio_caro != null ? d.precio_caro : d.precio_compra)
      * d.cantidad;
  }

  total = Math.round(total * 100) / 100;
  ahorro = Math.round(ahorro * 100) / 100;
  totalOptimo = Math.round(totalOptimo * 100) / 100;
  referencia = Math.round(referencia * 100) / 100;
  const pct = referencia > 0 ? (ahorro / referencia) * 100 : 0;

  return {
    totals: {},
    descuentos: {},
    // Desglose por producto (lo que la pagina muestra fila por fila).
    detalle,
    subtotal: total,
    total,
    total_optimo: totalOptimo,
    ahorro_potencial: Math.round((total - totalOptimo) * 100) / 100,
    ahorro,
    ahorro_dto: Math.round(ahorroDto * 100) / 100,
    ahorro_pct: Math.round(pct * 10) / 10,
    referencia,
    sin_datos: detalle.filter(d => d.sin_datos).length,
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
  if (!items.length) return res.json({ totals: {}, ahorro: 0, ahorro_pct: 0, descuentos: {}, detalle: [] });
  // Los supers tildados en la pagina: el carrito compra al mas barato de esos.
  // Sin la lista se usan todos los activos.
  const supersDeCompra = Array.isArray(req.body.supers) && req.body.supers.length
    ? req.body.supers.filter(s => typeof s === 'string')
    : null;
  const r = calcularAhorro(items, supersDeCompra);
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
    // `_cant` es sólo para porSuper: no tiene que viajar al navegador.
    detalle: r.detalle.map(({ _cant, ...d }) => d),
    prices: conPrecios,
    super_de_la_lista: porSuper(r.detalle),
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
  // El super es OPCIONAL (seccion 63, bandeja): al guardar la compra los
  // productos pasan a la bandeja y el super se asigna despues. Si viene, tiene
  // que existir; si no, la compra queda con store_id '' ("sin asignar").
  const store = store_id
    ? db.prepare('SELECT id FROM stores WHERE id = ?').get(String(store_id))
    : { id: '' };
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

    res.json({ success: true, id: info.lastInsertRowid, ahorro, ahorro_pct: calc.ahorro_pct, total, totals: calc.totals });
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Editar una compra del historial (seccion 66): fecha, super y los items
// (nombre, cantidad, precio, verificado, motivo). El total y el ahorro se
// recalculan.
app.put('/api/cart/:id', requireUser, (req, res) => {
  const id = parseInt(req.params.id);
  const dueno = db.prepare('SELECT user_id FROM cart_purchases WHERE id = ?').get(id);
  if (!dueno || dueno.user_id !== req.user.id) {
    return res.status(404).json({ error: 'Compra no encontrada' });
  }
  const { items, fecha, store_id } = req.body || {};
  try {
    const dia = fecha ? String(fecha).slice(0, 10) : null;
    if (dia) db.prepare('UPDATE cart_purchases SET fecha = ? WHERE id = ?').run(dia, id);
    if (store_id !== undefined) {
      const st = store_id ? db.prepare('SELECT id FROM stores WHERE id = ?').get(String(store_id)) : { id: '' };
      if (!st) return res.status(400).json({ error: 'Supermercado desconocido' });
      db.prepare('UPDATE cart_purchases SET store_id = ? WHERE id = ?').run(st.id, id);
    }
    if (Array.isArray(items)) {
      db.prepare('DELETE FROM cart_items WHERE purchase_id = ?').run(id);
      const insItem = db.prepare(`
        INSERT INTO cart_items (purchase_id, ean, nombre, cantidad, precio, precio_alterno, verificado, motivo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
      `);
      let total = 0;
      for (const it of items) {
        insItem.run(id, String(it.ean), it.nombre || null,
          it.cantidad || 1, it.precio ?? null, it.precio_alterno ?? null,
          it.verificado ?? null, it.motivo ?? null);
        total += (Number(it.precio) || 0) * (Number(it.cantidad) || 1);
      }
      db.prepare('UPDATE cart_purchases SET total = ? WHERE id = ?')
        .run(Math.round(total * 100) / 100, id);
    }
    res.json({ success: true });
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

// ---------------- PRUEBA DE TELEGRAM (seccion 68) ----------------
// Boton "Probar Telegram" en Configuracion de Gestionar: manda "pong 🏓" al
// chat con el token del entorno y contesta si llego. Es para CORROBORAR que
// los avisos llegan; no tiene nada que ver con las alertas.
// CORS abierto: el paquete (file://) la llama por el tunel publico.
app.get('/api/telegram/ping', async (req, res) => {
  res.set('Access-Control-Allow-Origin', '*');
  // Las variables de entorno mandan; si faltan, se usa config.txt de esta PC
  // (el archivo que ya tiene el token y el chat del bot).
  const cfg = leerConfigTxt();
  const token = process.env.TELEGRAM_TOKEN || cfg.TELEGRAM_TOKEN || '';
  const chat = process.env.TELEGRAM_CHAT_ID || cfg.TELEGRAM_CHAT_ID || '';
  if (!token || !chat) {
    return res.status(503).json({ ok: false,
      error: 'Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en el entorno del servidor.' });
  }
  try {
    const r = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: chat, text: 'pong 🏓 (MarketMax)' }),
    });
    const d = await r.json().catch(() => ({}));
    if (d.ok) return res.json({ ok: true, pong: true });
    return res.status(502).json({ ok: false,
      error: d.description || 'Telegram no acepto el mensaje' });
  } catch (e) {
    return res.status(502).json({ ok: false, error: e.message });
  }
});

const port = process.env.PORT || 3000;
app.listen(port, () => console.log(`\n🚀 MarketMax corriendo en http://localhost:${port}\n`));
