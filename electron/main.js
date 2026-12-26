'use strict';

const { app, BrowserWindow, Menu, dialog, shell, ipcMain, session } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');
const https = require('https');
const zlib = require('zlib');
const crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');
const AdmZip = require('adm-zip');
const { sha256, assetMap, parseJsonBuffer, aplicarDelta, verificarAsset } = require('./catalogo');
const { Outbox } = require('./outbox');
const { verifyUpdateManifest, compararVersiones, assetDeEdicion, UPDATE_PUBLIC_KEY } = require('./updater');

const pkg = require('./package.json');
const appDataRoot = process.env.MM_USER_DATA || path.join(app.getPath('appData'), 'MarketMax');
app.setPath('userData', appDataRoot);

const RES = app.isPackaged ? process.resourcesPath : (process.env.MM_RESOURCES || path.join(__dirname, 'build-resources'));
let EDITION = 'client';
try { EDITION = JSON.parse(fs.readFileSync(path.join(RES, 'edition.json'), 'utf8')).edition || 'client'; } catch (_) {}
const IS_DEV = EDITION === 'developer';
const APP_NAME = IS_DEV ? 'MarketMax Developer' : 'MarketMax';
const PREFERRED_PORT = IS_DEV ? 56211 : 56201;
const IS_OFFLINE = process.env.MM_OFFLINE === '1';

// Cada apertura muestra una versión y un dato útil distinto en la barra de la ventana.
const DATOS_CURIOSOS = [
  'El precio por unidad suele revelar qué envase conviene más.',
  'Los packs familiares no siempre son más baratos por kilo.',
  'Un producto exclusivo de una tienda no siempre es más caro.',
  'El historial de precios distingue una oferta real de un descuento permanente.',
  'La fecha del precio te dice si el dato de esa tienda es de hoy.',
  'Comparar antes de comprar no requiere cambiar de supermercado.',
  'Los productos de almacén suelen variar menos que los frescos.',
  'Si una tienda no está tildada, queda fuera de la comparación.',
  'Guardar una compra te permite ver cuánto ahorraste después.',
  'Un mismo producto puede tener distinto precio según la sucursal.',
  'Cargar la lista antes de salir ayuda a comparar con calma.',
  'Los precios pueden cambiar durante el día; mirá la fecha más reciente.',
  'Cayó el precio compara cada tienda contra su propio máximo reciente.',
  'Diferencia mínima filtra ofertas por cuánto más baratas son en otro lado.',
  'Exclusivo en este supermercado muestra productos que no aparecen en otra tienda.',
  'Tres vistas, una sola compra: precio, caída y exclusividad.',
];

function tituloVentana() {
  const dato = DATOS_CURIOSOS[Math.floor(Math.random() * DATOS_CURIOSOS.length)];
  return `${APP_NAME} (${pkg.version}) · ${dato}`;
}

const DATA_DIR = path.join(appDataRoot, 'data');
const CACHE_DIR = path.join(appDataRoot, 'cache');
const HISTORY_DIR = path.join(CACHE_DIR, 'historial');
const CATALOG_DIR = path.join(CACHE_DIR, 'catalog-server');
const CATALOG_DB = path.join(CACHE_DIR, 'catalogo.db');
const CATALOG_DB_VERSION = path.join(CACHE_DIR, 'catalogo.db.version');
const CATALOG_SHARDS_DIR = path.join(CACHE_DIR, 'catalogo-shards');
const OUTBOX_DIR = path.join(DATA_DIR, 'outbox');
const UPDATES_DIR = path.join(appDataRoot, 'updates');
const UI_DIR = path.join(__dirname, 'ui');
const ICON = path.join(RES, 'icon.ico');

let splash = null;
let mainWindow = null;
let localServer = null;
let backendProc = null;
let lockPath = null;
let lastPercent = 0;
let outbox = null;
let releaseCache = null;
let releaseCacheAt = 0;
let historyCache = Object.create(null);
let legacyHistoryCache = null;
let appUpdateEnCurso = false;
let backendBase = null;
let backendError = null;
let backendWaiters = [];
let catalogProc = null;
let catalogBase = null;
let catalogReady = Promise.resolve(null);
let saliendo = false;
let pendingDataNotify = null;

function notificarDatosActualizados(payload) {
  const wc = mainWindow && !mainWindow.isDestroyed() ? mainWindow.webContents : null;
  if (wc && !wc.isLoading()) { wc.send('mm-data-updated', payload); pendingDataNotify = null; }
  else pendingDataNotify = payload;
}

// Caché HTTP de Chromium acotada (las imágenes remotas la usan).
app.commandLine.appendSwitch('disk-cache-size', String(256 * 1024 * 1024));

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (_) { return fallback; }
}
function writeJson(file, value) {
  const tmp = file + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(value, null, 2), 'utf8');
  fs.renameSync(tmp, file);
}
function copyIfMissing(from, to) {
  if (!fs.existsSync(to) && fs.existsSync(from)) fs.copyFileSync(from, to);
}
function sleep(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }

function cuentasDoc() {
  return readJson(path.join(DATA_DIR, 'cuentas.json'), { accounts: {}, sessions: {}, config: {} });
}

/** Traduce el Bearer local a usuario leyendo las sesiones que ya valida el EXE. */
function usuarioDeToken(token) {
  if (!token) return null;
  try {
    const doc = cuentasDoc();
    const digest = crypto.createHash('sha256').update(token).digest('hex');
    const sesion = (doc.sessions || {})[digest];
    if (!sesion || (sesion.expira && sesion.expira * 1000 < Date.now())) return null;
    return sesion.usuario && doc.accounts && doc.accounts[sesion.usuario] ? sesion.usuario : null;
  } catch (_) { return null; }
}

function estadoDeCuenta(usuario) {
  try {
    const doc = cuentasDoc();
    return usuario && doc.accounts && doc.accounts[usuario] ? (doc.accounts[usuario].estado || {}) : {};
  } catch (_) { return {}; }
}

function initOutbox() {
  if (outbox) return outbox;
  try { outbox = new Outbox(OUTBOX_DIR); } catch (e) { console.warn('Outbox no disponible:', e.message); }
  return outbox;
}

/**
 * Cierre explícito de la app: corta el backend y el servidor local antes de
 * salir. Se usa desde la X (vía close), desde el botón Salir y como red de
 * seguridad para no dejar procesos hijos colgados.
 */
function salirForzado() {
  if (saliendo) return;
  saliendo = true;
  app.isQuitting = true;
  try { stopBackend(); } catch (_) {}
  try { stopCatalogServer(); } catch (_) {}
  try { if (localServer) { localServer.close(); localServer = null; } } catch (_) {}
  try { releaseLock(); } catch (_) {}
  try { if (splash && !splash.isDestroyed()) splash.destroy(); } catch (_) {}
  try { if (mainWindow && !mainWindow.isDestroyed()) mainWindow.destroy(); } catch (_) {}
  try { app.exit(0); } catch (_) {}
}

let outboxEnvio = false;
let outboxTimer = null;
function programarOutbox(delay) {
  clearTimeout(outboxTimer);
  outboxTimer = setTimeout(() => { flushOutbox().catch(() => {}); }, delay || 1500);
  if (outboxTimer.unref) outboxTimer.unref();
}

/** Envía la cola local al buzón KV del Worker. No la borra hasta recibir 2xx. */
async function flushOutbox() {
  if (!outbox || outboxEnvio || IS_OFFLINE) return;
  outboxEnvio = true;
  try {
    const doc = cuentasDoc();
    const accesos = (doc.config && doc.config.accesos) || {};
    const base = String(process.env.MM_WORKER_URL || (doc.config && doc.config.worker_url) || '').replace(/\/+$/, '');
    if (!base) return;
    const pendientes = outbox.pendientes();
    const cuentas = [...new Set(pendientes.map((e) => e.account_id))];
    let cambiado = false;
    for (const cuenta of cuentas) {
      const codigo = accesos[cuenta];
      if (!codigo) continue;
      let quedan = outbox.pendientes(cuenta);
      while (quedan.length) {
        const lote = quedan.slice(0, 200);
        let r;
        try {
          r = await httpJson(base + '/sync/push', 'POST', { codigo, device_id: outbox.data.device_id, events: lote }, 15000);
        } catch (_) { break; }
        if (!(r.status >= 200 && r.status < 300 && r.json && r.json.ok)) break;
        const aceptados = Array.isArray(r.json.aceptados) ? r.json.aceptados : [];
        if (!aceptados.length) break;
        outbox.confirmar(aceptados);
        cambiado = true;
        quedan = outbox.pendientes(cuenta);
      }
    }
    if (cambiado) notificarOutbox();
  } finally { outboxEnvio = false; }
}

function marcarBackendListo(url) {
  backendBase = new URL(url);
  const esperando = backendWaiters; backendWaiters = [];
  esperando.forEach((fn) => fn(backendBase));
}
function marcarBackendFallido(error) {
  backendError = error || new Error('El servidor local no respondió');
  const esperando = backendWaiters; backendWaiters = [];
  esperando.forEach((fn) => fn(null));
}
function esperarBackend() {
  if (backendBase) return Promise.resolve(backendBase);
  if (backendError) return Promise.resolve(null);
  return new Promise((resolve) => backendWaiters.push(resolve));
}

function sendProgress(percent, label) {
  lastPercent = Math.max(lastPercent, Math.min(100, Math.round(percent)));
  if (!splash || splash.isDestroyed()) return;
  splash.webContents.send('mm-progress', { percent: lastPercent, label: String(label || '') });
}
function sendSplashError(message) {
  if (splash && !splash.isDestroyed()) splash.webContents.send('mm-error', String(message || 'No se pudo iniciar MarketMax.'));
}
function notificarOutbox() {
  try {
    if (mainWindow && !mainWindow.isDestroyed() && outbox) mainWindow.webContents.send('mm-outbox-status', outbox.resumen());
  } catch (_) {}
}
function sendOutboxStatus() {
  notificarOutbox();
  programarOutbox(1200);
}

function processAlive(pid) {
  try { process.kill(pid, 0); return true; } catch (e) { return e && e.code === 'EPERM'; }
}
function acquireLock() {
  lockPath = path.join(appDataRoot, 'app.lock');
  try {
    const prev = JSON.parse(fs.readFileSync(lockPath, 'utf8'));
    if (prev.pid && processAlive(prev.pid)) return false;
  } catch (_) {}
  try { fs.unlinkSync(lockPath); } catch (_) {}
  fs.writeFileSync(lockPath, JSON.stringify({ pid: process.pid, edition: EDITION }));
  return true;
}
function releaseLock() {
  try {
    if (!lockPath) return;
    const d = JSON.parse(fs.readFileSync(lockPath, 'utf8'));
    if (d.pid === process.pid) fs.unlinkSync(lockPath);
  } catch (_) {}
}

function ensureBaseFiles() {
  fs.mkdirSync(DATA_DIR, { recursive: true });
  fs.mkdirSync(CACHE_DIR, { recursive: true });
  fs.mkdirSync(HISTORY_DIR, { recursive: true });
  fs.mkdirSync(OUTBOX_DIR, { recursive: true });
  fs.mkdirSync(UPDATES_DIR, { recursive: true });
  initOutbox();
  const backendDir = path.join(RES, 'backend');
  copyIfMissing(path.join(backendDir, 'cuentas.json'), path.join(DATA_DIR, 'cuentas.json'));
  copyIfMissing(path.join(backendDir, 'seed-version.json'), path.join(DATA_DIR, 'version.json'));
  copyIfMissing(path.join(backendDir, 'seed-version.json'), path.join(CACHE_DIR, 'version.json'));
  copyIfMissing(path.join(backendDir, 'seed-datos.json'), path.join(CACHE_DIR, 'datos.json'));
  const placeholder = path.join(DATA_DIR, 'MarketMax.html');
  if (!fs.existsSync(placeholder)) {
    fs.writeFileSync(placeholder, '<!doctype html><html lang="es"><meta charset="utf-8"><title>MarketMax</title><body><p>Servidor local de MarketMax activo.</p></body></html>', 'utf8');
  }
}

function startBackend() {
  return new Promise((resolve, reject) => {
    const exe = path.join(RES, 'backend', 'MarketMax.exe');
    let buf = '';
    let errbuf = '';
    let done = false;
    let timer = null;
    const finish = (err, url) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (err) {
        try { if (backendProc) backendProc.kill(); } catch (_) {}
        reject(err);
      } else resolve(url);
    };
    try {
      backendProc = spawn(exe, ['--no-abrir', '--sin-red', '--carpeta', DATA_DIR], {
        cwd: DATA_DIR, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
      });
    } catch (e) { reject(e); return; }
    timer = setTimeout(() => finish(new Error('El servidor local no respondió a tiempo. ' + errbuf.slice(-400))), 25000);
    backendProc.stdout.on('data', (d) => {
      buf = (buf + d.toString('utf8')).slice(-5000);
      const m = buf.match(/http:\/\/127\.0\.0\.1:\d+\/?/);
      if (m) finish(null, m[0]);
    });
    backendProc.stderr.on('data', (d) => { errbuf = (errbuf + d.toString('utf8')).slice(-3000); });
    backendProc.on('error', (e) => finish(e));
    backendProc.on('exit', (code) => {
      if (!done) finish(new Error('El servidor local terminó antes de abrir. Código ' + code + '. ' + errbuf.slice(-300)));
      else if (mainWindow && !app.isQuitting) console.warn('Backend terminó: ' + code);
    });
  });
}

function stopBackend() {
  if (!backendProc || !backendProc.pid) return;
  const pid = backendProc.pid;
  try {
    if (process.platform === 'win32') execFileSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore' });
    else backendProc.kill('SIGTERM');
  } catch (_) {}
  backendProc = null;
}

function leerVersionCatalogoDb() {
  try { return fs.readFileSync(CATALOG_DB_VERSION, 'utf8').trim(); } catch (_) { return ''; }
}

function versionCatalogoEsperada() {
  const state = readJson(path.join(CACHE_DIR, 'state.json'), null);
  if (state && state.catalogVersion) return String(state.catalogVersion);
  const v = readJson(path.join(CACHE_DIR, 'version.json'), {});
  return v && v.catalogo_version ? String(v.catalogo_version) : '';
}

function catalogoDbAlDia() {
  return fs.existsSync(CATALOG_DB) && !!leerVersionCatalogoDb()
    && leerVersionCatalogoDb() === versionCatalogoEsperada();
}

function asegurarRuntimeCatalogo() {
  const src = path.join(RES, 'catalog');
  if (!fs.existsSync(path.join(src, 'server.js'))) return false;
  const stamp = path.join(CATALOG_DIR, '.runtime-version');
  let actual = '';
  try { actual = fs.readFileSync(stamp, 'utf8').trim(); } catch (_) {}
  if (actual !== pkg.version || !fs.existsSync(path.join(CATALOG_DIR, 'server.js'))) {
    fs.rmSync(CATALOG_DIR, { recursive: true, force: true });
    fs.mkdirSync(CATALOG_DIR, { recursive: true });
    fs.cpSync(src, CATALOG_DIR, { recursive: true });
    fs.writeFileSync(stamp, pkg.version, 'utf8');
  }
  const sup = path.join(RES, 'sucursales.json');
  if (fs.existsSync(sup)) {
    try { fs.copyFileSync(sup, path.join(CACHE_DIR, 'sucursales.json')); } catch (_) {}
  }
  if (!fs.existsSync(CATALOG_DB)) {
    const seed = path.join(CATALOG_DIR, 'seed-catalogo.db');
    if (fs.existsSync(seed)) {
      fs.copyFileSync(seed, CATALOG_DB);
      let v = '';
      try { v = fs.readFileSync(path.join(CATALOG_DIR, 'seed-catalog-version.txt'), 'utf8').trim(); } catch (_) {}
      if (!v) {
        try { v = JSON.parse(fs.readFileSync(path.join(CACHE_DIR, 'version.json'), 'utf8')).catalogo_version || ''; } catch (_) {}
      }
      if (v) fs.writeFileSync(CATALOG_DB_VERSION, v, 'utf8');
    }
  }
  return fs.existsSync(CATALOG_DB) && fs.existsSync(path.join(CATALOG_DIR, 'server.js'));
}

function puertoLibreCatalogo() {
  return new Promise((resolve, reject) => {
    const s = http.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const p = s.address().port;
      s.close(() => resolve(p));
    });
  });
}

async function startCatalogServer() {
  if (catalogProc && catalogBase) return catalogBase;
  if (!asegurarRuntimeCatalogo() || !catalogoDbAlDia()) return null;
  const port = await puertoLibreCatalogo();
  const script = path.join(CATALOG_DIR, 'server.js');
  const env = Object.assign({}, process.env, {
    ELECTRON_RUN_AS_NODE: '1',
    PORT: String(port),
    MARKETMAX_DB: CATALOG_DB,
  });
  let child;
  try {
    child = spawn(process.execPath, [script], {
      cwd: CATALOG_DIR, env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
    });
  } catch (e) {
    console.warn('No se pudo iniciar catálogo local:', e.message);
    return null;
  }
  catalogProc = child;
  return await new Promise((resolve) => {
    let listo = false, out = '', err = '';
    const terminar = (url) => {
      if (listo) return;
      listo = true;
      clearTimeout(tm);
      if (url) { catalogBase = url; resolve(url); }
      else {
        if (catalogProc === child) catalogProc = null;
        catalogBase = null;
        try { child.kill(); } catch (_) {}
        resolve(null);
      }
    };
    const tm = setTimeout(() => {
      console.warn('Catálogo local no respondió a tiempo. ' + err.slice(-300));
      terminar(null);
    }, 30000);
    if (tm.unref) tm.unref();
    child.stdout.on('data', (d) => {
      out = (out + d.toString('utf8')).slice(-5000);
      if (out.includes('http://localhost:' + port) || out.includes('127.0.0.1:' + port)) {
        terminar('http://127.0.0.1:' + port);
      }
    });
    child.stderr.on('data', (d) => { err = (err + d.toString('utf8')).slice(-3000); });
    child.on('error', (e) => {
      console.warn('Catálogo local error:', e.message);
      terminar(null);
    });
    child.on('exit', (code) => {
      if (catalogProc === child) {
        catalogProc = null;
        catalogBase = null;
      }
      if (!listo) {
        console.warn('Catálogo local terminó al iniciar. Código ' + code + '. ' + err.slice(-300));
        terminar(null);
      }
    });
  });
}

function stopCatalogServer() {
  const child = catalogProc;
  if (!child) return;
  catalogProc = null;
  catalogBase = null;
  try {
    if (process.platform === 'win32') execFileSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
    else child.kill('SIGTERM');
  } catch (_) {}
}

function iniciarCatalogo() {
  catalogReady = startCatalogServer().catch((e) => {
    console.warn('No se pudo iniciar catálogo SQLite:', e.message);
    return null;
  });
  return catalogReady;
}

async function reiniciarCatalogo() {
  stopCatalogServer();
  return iniciarCatalogo();
}

function jsonResponse(res, status, obj) {
  const body = Buffer.from(JSON.stringify(obj));
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': body.length, 'Cache-Control': 'no-store' });
  res.end(body);
}
function staticFile(res, file, type) {
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }); res.end('No encontrado'); return; }
    res.writeHead(200, { 'Content-Type': type, 'Content-Length': data.length, 'Cache-Control': 'no-store' });
    res.end(data);
  });
}

/**
 * Proxy especial del guardado de cuenta: deja que el EXE valide y escriba,
 * y recién entonces encola en el outbox local las claves que cambiaron.
 */
function proxyEstadoPut(req, res, apiBase) {
  const chunks = [];
  let total = 0;
  req.on('data', (c) => {
    total += c.length;
    if (total <= 8 * 1024 * 1024) chunks.push(c);
  });
  req.on('end', () => {
    if (total > 8 * 1024 * 1024) return jsonResponse(res, 413, { error: 'Estado local demasiado grande' });
    const raw = Buffer.concat(chunks);
    let cuerpo;
    try { cuerpo = JSON.parse(raw.toString('utf8')); }
    catch (_) { return jsonResponse(res, 400, { error: 'Estado local inválido' }); }
    const token = String(req.headers.authorization || '').replace(/^Bearer\s+/i, '');
    const usuario = usuarioDeToken(token);
    const anterior = usuario ? estadoDeCuenta(usuario) : null;
    const headers = { ...req.headers, host: apiBase.host, 'content-length': String(raw.length) };
    delete headers['accept-encoding'];
    const upstream = http.request({
      hostname: apiBase.hostname, port: apiBase.port, path: req.url, method: 'PUT', headers,
    }, (up) => {
      const partes = [];
      up.on('data', (c) => partes.push(c));
      up.on('end', () => {
        const outHeaders = { ...up.headers };
        delete outHeaders['transfer-encoding'];
        res.writeHead(up.statusCode || 502, outHeaders);
        res.end(Buffer.concat(partes));
        if (up.statusCode >= 200 && up.statusCode < 300 && usuario) {
          try {
            const cambios = initOutbox() && outbox.registrarEstado(usuario, anterior, cuerpo.state || {});
            if (cambios) sendOutboxStatus();
          } catch (e) { console.warn('No se pudo encolar el cambio:', e.message); }
        }
      });
    });
    upstream.on('error', () => {
      try { jsonResponse(res, 502, { error: 'Servidor local no disponible' }); } catch (_) {}
    });
    upstream.end(raw);
  });
}

function proxyLocal(req, res, apiBase) {
  const headers = { ...req.headers, host: apiBase.host };
  delete headers['accept-encoding'];
  const upstream = http.request({
    hostname: apiBase.hostname, port: apiBase.port, path: req.url, method: req.method, headers,
  }, (up) => {
    const outHeaders = { ...up.headers };
    delete outHeaders['transfer-encoding'];
    res.writeHead(up.statusCode || 502, outHeaders);
    up.pipe(res);
  });
  upstream.on('error', () => { try { jsonResponse(res, 502, { error: 'Servidor local no disponible' }); } catch (_) {} });
  req.pipe(upstream);
}

function proxyCatalogo(req, res, apiBase) {
  const reqUrl = new URL(req.url, 'http://127.0.0.1');
  const destino = reqUrl.pathname.replace(/^\/api\/catalog/, '/api') + reqUrl.search;
  const headers = { ...req.headers, host: apiBase.host };
  delete headers['accept-encoding'];
  const upstream = http.request({
    hostname: apiBase.hostname, port: apiBase.port, path: destino, method: req.method, headers,
  }, (up) => {
    const outHeaders = { ...up.headers };
    delete outHeaders['transfer-encoding'];
    res.writeHead(up.statusCode || 502, outHeaders);
    up.pipe(res);
  });
  upstream.on('error', () => { try { jsonResponse(res, 502, { error: 'Catálogo local no disponible' }); } catch (_) {} });
  req.pipe(upstream);
}

function createLocalHandler() {
  return (req, res) => {
    const reqUrl = new URL(req.url, 'http://127.0.0.1');
    const pathname = reqUrl.pathname;
    if (req.method === 'GET' && (pathname === '/' || pathname === '/index.html')) {
      return staticFile(res, path.join(UI_DIR, 'index.html'), 'text/html; charset=utf-8');
    }
    if (req.method === 'GET' && pathname === '/modo-local.js') {
      return staticFile(res, path.join(UI_DIR, 'modo-local.js'), 'application/javascript; charset=utf-8');
    }
    if (req.method === 'GET' && pathname === '/datos.json') {
      return staticFile(res, path.join(CACHE_DIR, 'datos.json'), 'application/json; charset=utf-8');
    }
    if (req.method === 'GET' && pathname === '/version.json') {
      return staticFile(res, path.join(CACHE_DIR, 'version.json'), 'application/json; charset=utf-8');
    }
    if (req.method === 'GET' && pathname === '/api/stats') return jsonResponse(res, 200, { modo: 'local' });
    if (pathname === '/favicon.ico') { res.writeHead(204); return res.end(); }
    if (pathname.startsWith('/api/catalog/')) {
      catalogReady.then((url) => {
        if (!url) return jsonResponse(res, 503, { error: 'Catálogo local no disponible' });
        proxyCatalogo(req, res, new URL(url));
      }).catch(() => {
        try { jsonResponse(res, 503, { error: 'Catálogo local no disponible' }); } catch (_) {}
      });
      return;
    }
    if (pathname.startsWith('/api/local/')) {
      // La ventana y la caché local abren antes que el EXE de cuentas. Las
      // llamadas de sesión esperan a que termine de arrancar, sin bloquear la UI.
      esperarBackend().then((apiBase) => {
        if (!apiBase) return jsonResponse(res, 503, { error: 'El servicio de cuentas está iniciando. Probá de nuevo en unos segundos.' });
        if (pathname === '/api/local/state' && req.method === 'PUT') proxyEstadoPut(req, res, apiBase);
        else proxyLocal(req, res, apiBase);
      }).catch(() => { try { jsonResponse(res, 502, { error: 'Servidor local no disponible' }); } catch (_) {} });
      return;
    }
    if (pathname.startsWith('/api/')) return jsonResponse(res, 404, { error: 'No encontrado' });
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('No encontrado');
  };
}

function listen(port, handler) {
  return new Promise((resolve, reject) => {
    const server = http.createServer(handler);
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => resolve(server));
  });
}
async function startLocalServer() {
  const handler = createLocalHandler();
  let lastErr = null;
  for (let i = 0; i < 25; i++) {
    try {
      const server = await listen(PREFERRED_PORT + i, handler);
      localServer = server;
      return `http://127.0.0.1:${server.address().port}/`;
    } catch (e) { lastErr = e; if (e.code !== 'EADDRINUSE') throw e; }
  }
  throw lastErr || new Error('No hay puerto libre para el servidor local');
}

function httpsBuffer(url, timeoutMs) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, { headers: { 'User-Agent': 'MarketMaxElectron/' + pkg.version, 'Accept': 'application/vnd.github+json' } }, (res) => {
      if ([301, 302, 303, 307, 308].includes(res.statusCode) && res.headers.location) {
        res.resume();
        return httpsBuffer(new URL(res.headers.location, url).toString(), timeoutMs).then(resolve, reject);
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error('HTTP ' + res.statusCode)); }
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => resolve(Buffer.concat(chunks)));
    });
    req.setTimeout(timeoutMs || 10000, () => req.destroy(new Error('Tiempo agotado')));
    req.on('error', reject);
  });
}
function download(url, dest, onProgress, redirects) {
  redirects = redirects || 0;
  return new Promise((resolve, reject) => {
    const req = https.get(url, { headers: { 'User-Agent': 'MarketMaxElectron/' + pkg.version } }, (res) => {
      if ([301, 302, 303, 307, 308].includes(res.statusCode) && res.headers.location && redirects < 6) {
        res.resume();
        return download(new URL(res.headers.location, url).toString(), dest, onProgress, redirects + 1).then(resolve, reject);
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error('HTTP ' + res.statusCode)); }
      const total = parseInt(res.headers['content-length'] || '0', 10);
      let received = 0;
      const out = fs.createWriteStream(dest);
      res.on('data', (c) => {
        out.write(c);
        received += c.length;
        try { onProgress(received, total); } catch (_) {}
      });
      res.on('end', () => out.end());
      out.on('close', () => resolve({ received, total }));
      out.on('error', reject);
      res.on('error', reject);
    });
    req.setTimeout(20000, () => req.destroy(new Error('Tiempo agotado durante la descarga')));
    req.on('error', reject);
  });
}

async function fetchLatestRelease(force) {
  const now = Date.now();
  if (!force && releaseCache && now - releaseCacheAt < 60000) return releaseCache;
  const raw = await httpsBuffer('https://api.github.com/repos/Jhonn1305/marketmax/releases/latest', 9000);
  const release = JSON.parse(raw.toString('utf8'));
  const assets = assetMap(release);
  const pkgAsset = assets['marketmax-paquete.zip'];
  if (!pkgAsset && !assets['catalogo-manifiesto.json']) throw new Error('El Release no tiene datos de catálogo');
  releaseCache = {
    tag: release.tag_name,
    updatedAt: release.published_at || release.created_at,
    size: pkgAsset ? pkgAsset.size : 0,
    url: pkgAsset ? pkgAsset.browser_download_url : '',
    assets,
  };
  releaseCacheAt = now;
  return releaseCache;
}

/**
 * Busca la actualización de la app entre los últimos Releases. No depende de
 * que el Release diario de datos tenga copiado app-update.json: la 1.1.1 podía
 * quedar ciega cuando aparecía un Release de datos más nuevo.
 */
async function buscarActualizacionApp() {
  let mejor = null;
  // Se pagina hasta 500 Releases: así un Release diario de datos sin
  // app-update.json no deja ciego al actualizador durante más de un año.
  for (let pagina = 1; pagina <= 5; pagina++) {
    const raw = await httpsBuffer('https://api.github.com/repos/Jhonn1305/marketmax/releases?per_page=100&page=' + pagina, 12000);
    const releases = JSON.parse(raw.toString('utf8'));
    if (!Array.isArray(releases) || !releases.length) break;
    for (const rel of releases) {
      if (!rel || rel.draft || rel.prerelease) continue;
      const assets = assetMap(rel);
      const manAsset = assets['app-update.json'];
      if (!manAsset) continue;
      let manifest;
      try {
        manifest = JSON.parse((await httpsBuffer(manAsset.browser_download_url, 12000)).toString('utf8'));
        verifyUpdateManifest(manifest, UPDATE_PUBLIC_KEY);
      } catch (_) { continue; }
      if (compararVersiones(manifest.version, pkg.version) <= 0) continue;
      if (manifest.min_app_version && compararVersiones(pkg.version, manifest.min_app_version) < 0) continue;
      const asset = assetDeEdicion(manifest, EDITION);
      const releaseAsset = asset && assets[asset.name];
      if (!asset || !releaseAsset) continue;
      if (!mejor || compararVersiones(manifest.version, mejor.manifest.version) > 0) {
        mejor = { manifest, asset, releaseAsset };
      }
    }
    if (releases.length < 100) break;
  }
  return mejor;
}

function versionCatalogoEnCache(dataFile, versionFile, state) {
  try {
    const d = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
    if (d && d.catalogo_version) return String(d.catalogo_version);
    if (state && state.catalogVersion) return String(state.catalogVersion);
    if (d && d.fecha_datos) return String(d.fecha_datos);
  } catch (_) {}
  const v = readJson(versionFile, {});
  return v && v.fecha_datos ? String(v.fecha_datos) : null;
}

function estadoDespuesDeCatalogo(info, manifest, version, extra) {
  let hist = null;
  try {
    hist = manifest.historial ? JSON.parse(JSON.stringify(manifest.historial)) : null;
    if (hist && hist.assets && info.assets) {
      for (const a of Object.values(hist.assets)) {
        const rel = a && a.name && info.assets[a.name];
        if (rel && rel.browser_download_url) a.browser_download_url = rel.browser_download_url;
      }
    }
  } catch (_) { hist = null; }
  return Object.assign({
    tag: info.tag, updatedAt: info.updatedAt || null,
    checkedAt: new Date().toISOString(),
    catalogVersion: manifest.to_version,
    schema: 2,
    history: hist,
    snapshot: manifest.snapshot ? { name: manifest.snapshot.name, sha256: manifest.snapshot.sha256 } : null,
  }, extra || {});
}

async function descargarArchivoRelease(asset, tempFile, label, onProgress) {
  if (!asset || !asset.browser_download_url) throw new Error('Falta el archivo ' + label + ' en el Release');
  try { fs.unlinkSync(tempFile); } catch (_) {}
  await download(asset.browser_download_url, tempFile, onProgress || (() => {}));
  return fs.readFileSync(tempFile);
}

async function instalarBaseCatalogo(info, manifest) {
  const db = manifest && manifest.database;
  if (!db || !db.name) return false;
  const asset = info.assets && info.assets[db.name];
  if (!asset) throw new Error('Falta la base del catálogo en el Release');
  const tmpGz = path.join(CACHE_DIR, 'catalogo.db.download.gz');
  sendProgress(24, 'Descargando índice local');
  const comprimido = await descargarArchivoRelease(asset, tmpGz, 'la base del catálogo', (received, total) => {
    const denom = total > 0 ? total : Math.max(db.bytes || 1, 1);
    sendProgress(25 + Math.min(1, received / denom) * 42, 'Descargando índice local');
  });
  verificarAsset(comprimido, db, 'La base del catálogo');
  let raw;
  try { raw = zlib.gunzipSync(comprimido); } catch (e) { throw new Error('La base local llegó dañada.'); }
  if (raw.length < 16 || raw.slice(0, 16).toString('latin1') !== 'SQLite format 3\u0000') {
    throw new Error('La base local no es SQLite válido.');
  }
  const tmpDb = CATALOG_DB + '.new';
  fs.writeFileSync(tmpDb, raw);
  sendProgress(72, 'Cambiando al índice SQLite');
  stopCatalogServer();
  try {
    fs.renameSync(tmpDb, CATALOG_DB);
  } catch (_) {
    fs.copyFileSync(tmpDb, CATALOG_DB);
    try { fs.unlinkSync(tmpDb); } catch (_) {}
  }
  fs.writeFileSync(CATALOG_DB_VERSION, String(manifest.to_version), 'utf8');
  try { fs.unlinkSync(tmpGz); } catch (_) {}
  await iniciarCatalogo();
  return true;
}

function ejecutarPreparadorCatalogo(args) {
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(process.execPath, [path.join(CATALOG_DIR, 'preparar_runtime.js'), ...args], {
        cwd: CATALOG_DIR,
        env: Object.assign({}, process.env, { ELECTRON_RUN_AS_NODE: '1' }),
        windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
      });
    } catch (e) { reject(e); return; }
    let out = '', err = '', listo = false;
    const terminar = (e) => {
      if (listo) return;
      listo = true;
      clearTimeout(tm);
      if (e) reject(e); else resolve(out);
    };
    const tm = setTimeout(() => {
      try { child.kill(); } catch (_) {}
      terminar(new Error('El armado por tiendas demoró demasiado'));
    }, 180000);
    if (tm.unref) tm.unref();
    child.stdout.on('data', (d) => { out = (out + d.toString('utf8')).slice(-4000); });
    child.stderr.on('data', (d) => { err = (err + d.toString('utf8')).slice(-4000); });
    child.on('error', (e) => terminar(e));
    child.on('exit', (code) => {
      if (code === 0) terminar(null);
      else terminar(new Error('No se pudo armar el catálogo por tiendas: ' + (err.split('\n')[0] || ('código ' + code))));
    });
  });
}

async function instalarCatalogoShards(info, manifest) {
  const base = manifest && manifest.base_database;
  const todos = (manifest && manifest.stores) || [];
  const stores = todos.filter((s) => s && s.asset && s.modo !== 'sombra' && s.activo !== false);
  if (!base || !stores.length) return false;
  for (const s of stores) {
    if (!s.asset || !info.assets || !info.assets[s.asset.name]) {
      throw new Error('Falta el shard de ' + (s.id || '?') + ' en el Release');
    }
  }
  fs.rmSync(CATALOG_SHARDS_DIR, { recursive: true, force: true });
  fs.mkdirSync(CATALOG_SHARDS_DIR, { recursive: true });
  const baseGz = path.join(CACHE_DIR, 'catalogo-base.download.gz');
  try {
    const baseAsset = info.assets && info.assets[base.name];
    if (!baseAsset) throw new Error('Falta la base del catálogo en el Release');
    sendProgress(20, 'Descargando base por tiendas');
    const comprimido = await descargarArchivoRelease(baseAsset, baseGz, 'la base del catálogo', (received, total) => {
      const denom = total > 0 ? total : Math.max(base.bytes || 1, 1);
      sendProgress(21 + Math.min(1, received / denom) * 16, 'Descargando base por tiendas');
    });
    verificarAsset(comprimido, base, 'La base del catálogo');
    let raw;
    try { raw = zlib.gunzipSync(comprimido); } catch (e) { throw new Error('La base local llegó dañada.'); }
    if (raw.length < 16 || raw.slice(0, 16).toString('latin1') !== 'SQLite format 3\u0000') {
      throw new Error('La base local no es SQLite válido.');
    }
    const baseTmp = path.join(CATALOG_SHARDS_DIR, 'catalogo-base.db');
    fs.writeFileSync(baseTmp, raw);
    const totalBytes = stores.reduce((n, s) => n + Math.max(s.asset.bytes || 1, 1), 1);
    let hechos = 0;
    for (const s of stores) {
      const shardTmp = path.join(CATALOG_SHARDS_DIR, s.asset.name);
      const buf = await descargarArchivoRelease(info.assets[s.asset.name], shardTmp, 'el shard ' + s.id, (received, total) => {
        const denom = total > 0 ? total : Math.max(s.asset.bytes || 1, 1);
        sendProgress(37 + Math.min(1, (hechos + received) / totalBytes) * 26, 'Descargando ofertas por tienda');
      });
      verificarAsset(buf, s.asset, 'El shard de ' + s.id);
      hechos += buf.length;
    }
    const tmpDb = CATALOG_DB + '.new';
    sendProgress(64, 'Armando catálogo por tiendas');
    await ejecutarPreparadorCatalogo(['--base', baseTmp, '--shards', CATALOG_SHARDS_DIR, '--out', tmpDb]);
    if (!fs.existsSync(tmpDb) || fs.statSync(tmpDb).size < 200) {
      throw new Error('El catálogo armado no existe');
    }
    sendProgress(78, 'Cambiando al catálogo por tiendas');
    stopCatalogServer();
    try {
      fs.renameSync(tmpDb, CATALOG_DB);
    } catch (_) {
      fs.copyFileSync(tmpDb, CATALOG_DB);
      try { fs.unlinkSync(tmpDb); } catch (_) {}
    }
    fs.writeFileSync(CATALOG_DB_VERSION, String(manifest.to_version), 'utf8');
    await iniciarCatalogo();
    return true;
  } finally {
    try {
      fs.rmSync(CATALOG_SHARDS_DIR, { recursive: true, force: true });
      fs.unlinkSync(baseGz);
    } catch (_) {}
  }
}

async function instalarCatalogo(info, manifest) {
  if (manifest && manifest.base_database) {
    try {
      if (await instalarCatalogoShards(info, manifest)) return true;
    } catch (e) {
      console.warn('No se pudo armar el catálogo por tiendas; cae a la DB global:', e.message);
      try { fs.rmSync(CATALOG_DB + '.new', { force: true }); } catch (_) {}
    }
  }
  return instalarBaseCatalogo(info, manifest);
}

/**
 * Actualiza el catálogo del portable.
 * - Si el build publica `catalogo-manifiesto.json`, usa snapshot liviano o delta diario.
 * - Si solo existe el Release histórico, mantiene compatibilidad con el ZIP anterior.
 */
async function maybeUpdateData() {
  if (IS_OFFLINE) { sendProgress(84, 'Modo sin conexión: uso los precios guardados'); return false; }
  const stateFile = path.join(CACHE_DIR, 'state.json');
  const dataFile = path.join(CACHE_DIR, 'datos.json');
  const versionFile = path.join(CACHE_DIR, 'version.json');
  let info = null;
  try { info = await fetchLatestRelease(false); }
  catch (e) {
    if (fs.existsSync(dataFile)) {
      sendProgress(85, 'No hay conexión: siguen los últimos precios guardados');
      throw new Error('No pude consultar el catálogo nuevo: ' + e.message);
    }
    throw new Error('No pude descargar los precios y no hay una copia guardada. ' + e.message);
  }
  const state = readJson(stateFile, null);
  const localVersion = versionCatalogoEnCache(dataFile, versionFile, state);
  const manifestAsset = info.assets && info.assets['catalogo-manifiesto.json'];

  if (manifestAsset) {
    let manifest;
    try {
      manifest = parseJsonBuffer(await httpsBuffer(manifestAsset.browser_download_url, 12000), 'catalogo-manifiesto.json');
    } catch (e) {
      console.warn('Manifiesto de catálogo ilegible:', e.message);
    }
    if (manifest && manifest.schema === 2 && manifest.to_version) {
      const appCompatible = !manifest.min_app_version || compararVersiones(pkg.version, manifest.min_app_version) >= 0;
      if (appCompatible && String(localVersion || '') === String(manifest.to_version) && fs.existsSync(dataFile)) {
        if ((manifest.database || manifest.base_database) && !catalogoDbAlDia()) {
          try { await instalarCatalogo(info, manifest); }
          catch (e) { console.warn('No se pudo actualizar el índice local:', e.message); }
        }
        sendProgress(83, 'Los precios ya están al día');
        return false;
      }
      if (appCompatible && manifest.delta && String(manifest.delta.from_version || '') === String(localVersion || '') && fs.existsSync(dataFile)) {
        const deltaAsset = info.assets[manifest.delta.name];
        const tmpDelta = path.join(CACHE_DIR, 'catalogo.delta.download');
        sendProgress(18, 'Descargando cambios de hoy');
        try {
          const buf = await descargarArchivoRelease(deltaAsset, tmpDelta, 'el delta', (received, total) => {
            const denom = total > 0 ? total : Math.max(manifest.delta.bytes || 1, 1);
            sendProgress(19 + Math.min(1, received / denom) * 46, 'Descargando cambios de hoy');
          });
          verificarAsset(buf, manifest.delta, 'El delta de precios');
          sendProgress(72, 'Aplicando los cambios de hoy');
          const delta = parseJsonBuffer(zlib.gunzipSync(buf), 'El delta de precios');
          const actual = parseJsonBuffer(fs.readFileSync(dataFile), 'El catálogo guardado');
          const nuevo = aplicarDelta(actual, delta);
          const nuevaVersion = Object.assign({}, readJson(versionFile, {}), {
            fecha_datos: nuevo.fecha_datos || null,
            generado: nuevo.generado || null,
            productos: nuevo.productos.length,
            desde_historial: nuevo.desde_historial || null,
            catalogo_version: manifest.to_version,
          });
          const tmpDatos = dataFile + '.tmp';
          const tmpVersion = versionFile + '.tmp';
          fs.writeFileSync(tmpDatos, JSON.stringify(nuevo), 'utf8');
          fs.writeFileSync(tmpVersion, JSON.stringify(nuevaVersion, null, 2), 'utf8');
          fs.renameSync(tmpDatos, dataFile);
          fs.renameSync(tmpVersion, versionFile);
          writeJson(stateFile, estadoDespuesDeCatalogo(info, manifest, nuevaVersion, { bytes: buf.length }));
          try { fs.unlinkSync(tmpDelta); } catch (_) {}
          if (manifest.database || manifest.base_database) {
            try { await instalarCatalogo(info, manifest); }
            catch (e) { console.warn('No se pudo actualizar el índice local:', e.message); }
          }
          sendProgress(88, 'Cambios de hoy aplicados');
          historyCache = Object.create(null); legacyHistoryCache = null;
          notificarDatosActualizados({ version: manifest.to_version, delta: true });
          return true;
        } catch (e) {
          try { fs.unlinkSync(tmpDelta); } catch (_) {}
          console.warn('El delta falló, paso al snapshot:', e.message);
        }
      }
      if (appCompatible && manifest.snapshot && manifest.snapshot.name) {
        const snapAsset = info.assets[manifest.snapshot.name];
        const temp = path.join(CACHE_DIR, 'catalogo.snapshot.download.zip');
        sendProgress(18, 'Descargando precios de hoy');
        try {
          const buf = await descargarArchivoRelease(snapAsset, temp, 'el snapshot', (received, total) => {
            const denom = total > 0 ? total : Math.max(manifest.snapshot.bytes || 1, 1);
            sendProgress(19 + Math.min(1, received / denom) * 58, 'Descargando precios de hoy');
          });
          verificarAsset(buf, manifest.snapshot, 'El catálogo de precios');
          sendProgress(80, 'Acomodando la góndola...');
          let zip;
          try { zip = new AdmZip(buf); } catch (e) { throw new Error('El ZIP de precios llegó dañado.'); }
          const datosEntry = zip.getEntry('datos.json');
          const versionEntry = zip.getEntry('version.json');
          if (!datosEntry || !versionEntry) throw new Error('El snapshot no tiene datos.json/version.json');
          const datosBuf = datosEntry.getData();
          const datos = parseJsonBuffer(datosBuf, 'datos.json');
          if (!datos || !Array.isArray(datos.productos)) throw new Error('datos.json inválido');
          const version = parseJsonBuffer(versionEntry.getData(), 'version.json');
          const tmpDatos = dataFile + '.tmp';
          const tmpVersion = versionFile + '.tmp';
          fs.writeFileSync(tmpDatos, datosBuf);
          fs.writeFileSync(tmpVersion, JSON.stringify(Object.assign({}, version, { catalogo_version: manifest.to_version }), null, 2), 'utf8');
          fs.renameSync(tmpDatos, dataFile);
          fs.renameSync(tmpVersion, versionFile);
          writeJson(stateFile, estadoDespuesDeCatalogo(info, manifest, version, { bytes: buf.length }));
          try { fs.unlinkSync(temp); } catch (_) {}
          if (manifest.database || manifest.base_database) {
            try { await instalarCatalogo(info, manifest); }
            catch (e) { console.warn('No se pudo actualizar el índice local:', e.message); }
          }
          sendProgress(88, 'Precios actualizados');
          historyCache = Object.create(null); legacyHistoryCache = null;
          notificarDatosActualizados({ version: manifest.to_version, delta: false });
          return true;
        } catch (e) {
          try { fs.unlinkSync(temp); } catch (_) {}
          console.warn('El snapshot nuevo falló, pruebo el formato anterior:', e.message);
        }
      }
    }
  }

  // Compatibilidad con Releases anteriores (sin manifiesto liviano).
  const pkgAsset = info.assets && info.assets['marketmax-paquete.zip'];
  if (!pkgAsset) {
    if (fs.existsSync(dataFile)) { sendProgress(85, 'No hay actualización aplicable: siguen los precios guardados'); return false; }
    throw new Error('El Release no tiene un catálogo descargable');
  }
  if (state && state.tag === info.tag && state.updatedAt === info.updatedAt && fs.existsSync(dataFile)) {
    sendProgress(83, 'Los precios ya están al día');
    return false;
  }
  const temp = path.join(CACHE_DIR, 'marketmax-paquete.download.zip');
  sendProgress(17, 'Descargando precios de hoy');
  try { fs.unlinkSync(temp); } catch (_) {}
  await download(pkgAsset.browser_download_url, temp, (received, total) => {
    const denom = total > 0 ? total : Math.max(pkgAsset.size || 1, 1);
    sendProgress(18 + Math.min(1, received / denom) * 62, 'Descargando precios de hoy');
  });
  sendProgress(82, 'Acomodando la góndola...');
  let zip;
  try { zip = new AdmZip(temp); } catch (e) { try { fs.unlinkSync(temp); } catch (_) {} throw new Error('El ZIP de precios llegó dañado.'); }
  const datosEntry = zip.getEntry('datos.json');
  const versionEntry = zip.getEntry('version.json');
  if (!datosEntry || !versionEntry) throw new Error('El paquete de precios no tiene datos.json/version.json');
  const datos = JSON.parse(datosEntry.getData().toString('utf8'));
  if (!datos || !Array.isArray(datos.productos)) throw new Error('datos.json inválido');
  const version = JSON.parse(versionEntry.getData().toString('utf8'));
  const tmpDatos = dataFile + '.tmp';
  const tmpVersion = versionFile + '.tmp';
  fs.writeFileSync(tmpDatos, datosEntry.getData());
  fs.writeFileSync(tmpVersion, JSON.stringify(version, null, 2), 'utf8');
  fs.renameSync(tmpDatos, dataFile);
  fs.renameSync(tmpVersion, versionFile);
  writeJson(stateFile, {
    tag: info.tag, updatedAt: info.updatedAt, size: pkgAsset.size, checkedAt: new Date().toISOString(),
    catalogVersion: version.fecha_datos || info.tag, schema: datos.schema || 1, legacy: true,
  });
  try { fs.unlinkSync(temp); } catch (_) {}
  sendProgress(86, 'Precios actualizados');
  notificarDatosActualizados({ version: info.tag, delta: false });
  return true;
}

let actualizandoDatos = false;
async function actualizarDatosConReintento() {
  if (actualizandoDatos) return false;
  actualizandoDatos = true;
  try {
    const cambio = await maybeUpdateData();
    if (cambio) sendOutboxStatus();
    setTimeout(precargarHistorial, 1200);
    return cambio;
  } catch (e) {
    console.warn('Actualización de datos falló:', e.message);
    const t = setTimeout(() => { actualizarDatosConReintento(); }, 120000);
    if (t.unref) t.unref();
    return false;
  } finally {
    actualizandoDatos = false;
  }
}

/** Historial bajo demanda: descarga solo el fragmento de la primera cifra del EAN. */
async function historialDeEan(ean) {
  ean = String(ean || '').trim();
  if (!ean) return {};
  const state = readJson(path.join(CACHE_DIR, 'state.json'), {});
  if (state && state.legacy) {
    if (!legacyHistoryCache) legacyHistoryCache = readJson(path.join(CACHE_DIR, 'datos.json'), {});
    return (legacyHistoryCache.historial && legacyHistoryCache.historial[ean]) || {};
  }
  const digit = /^\d$/.test(ean.charAt(0)) ? ean.charAt(0) : '0';
  const info = state && state.history && state.history.assets && state.history.assets[digit];
  if (!info) return {};
  if (historyCache[digit]) return historyCache[digit][ean] || {};
  fs.mkdirSync(HISTORY_DIR, { recursive: true });
  const archivo = path.join(HISTORY_DIR, 'shard-' + digit + '.json.gz');
  let stat = null;
  try { stat = fs.statSync(archivo); } catch (_) {}
const control = state.checkedAt ? Date.parse(state.checkedAt) : 0;
const viejo = stat && ((control && stat.mtimeMs < control) || Date.now() - stat.mtimeMs > 24 * 3600 * 1000);
  if (stat && !viejo) {
    try {
      const d = parseJsonBuffer(zlib.gunzipSync(fs.readFileSync(archivo)), 'historial');
      historyCache[digit] = d.historial || {};
      return historyCache[digit][ean] || {};
    } catch (_) {}
  }
  let asset = info.browser_download_url ? info : null;
  if (!asset) {
    try {
      const rel = await fetchLatestRelease(false);
      asset = rel.assets && rel.assets[info.name];
    } catch (_) {}
  }
  if (asset && asset.browser_download_url) {
    try {
      const buf = await httpsBuffer(asset.browser_download_url, 20000);
      if (info.sha256 || info.bytes) verificarAsset(buf, info, 'El historial');
      const d = parseJsonBuffer(zlib.gunzipSync(buf), 'historial');
      const tmp = archivo + '.tmp';
      fs.writeFileSync(tmp, buf);
      fs.renameSync(tmp, archivo);
      historyCache[digit] = d.historial || {};
      return historyCache[digit][ean] || {};
    } catch (e) { console.warn('Historial bajo demanda:', e.message); }
  }
  if (stat) {
    try {
      const d = parseJsonBuffer(zlib.gunzipSync(fs.readFileSync(archivo)), 'historial');
      historyCache[digit] = d.historial || {};
      return historyCache[digit][ean] || {};
    } catch (_) {}
  }
  return {};
}

async function precargarHistorial() {
  const state = readJson(path.join(CACHE_DIR, 'state.json'), {});
  if (!state || state.legacy || !state.history || !state.history.assets) return;
  for (let d = 0; d <= 9; d++) {
    if (!state.history.assets[String(d)]) continue;
    try { await historialDeEan(String(d) + '000000000000'); } catch (_) {}
  }
}

/* ---------------- Confirmaciones de actualización al Worker ---------------- */

function httpJson(urlString, method, body, timeoutMs) {
  return new Promise((resolve, reject) => {
    let parsed;
    try { parsed = new URL(urlString); } catch (e) { reject(e); return; }
    const lib = parsed.protocol === 'http:' ? http : https;
    const data = body == null ? null : Buffer.from(JSON.stringify(body), 'utf8');
    const req = lib.request({
      protocol: parsed.protocol, hostname: parsed.hostname, port: parsed.port || undefined,
      path: parsed.pathname + parsed.search, method: method || 'GET',
      headers: data ? { 'Content-Type': 'application/json', 'Content-Length': data.length, 'User-Agent': 'MarketMaxElectron/' + pkg.version } : {},
    }, (res) => {
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        let json = null;
        try { json = text ? JSON.parse(text) : null; } catch (_) {}
        resolve({ status: res.statusCode || 0, json, text });
      });
    });
    req.setTimeout(timeoutMs || 12000, () => req.destroy(new Error('Tiempo agotado')));
    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });
}

function archivoConfirmaciones() {
  return path.join(DATA_DIR, 'update-confirmations.json');
}

function leerConfirmaciones() {
  const d = readJson(archivoConfirmaciones(), { schema: 1, events: [] });
  return d && Array.isArray(d.events) ? d : { schema: 1, events: [] };
}

function encolarConfirmacion(estado, manifest, asset) {
  try {
    const cola = leerConfirmaciones();
    cola.events.push({
      event_id: crypto.randomUUID(),
      version: manifest.version,
      sha256: asset.sha256,
      edition: EDITION,
      estado,
      ts: new Date().toISOString(),
      device_id: initOutbox() ? outbox.data.device_id : null,
      intentos: 0, proximo: 0,
    });
    if (cola.events.length > 100) cola.events = cola.events.slice(-100);
    writeJson(archivoConfirmaciones(), cola);
    setTimeout(() => { flushConfirmaciones().catch(() => {}); }, 1500);
  } catch (e) { console.warn('No se pudo encolar confirmación:', e.message); }
}

let confirmacionesEnviando = false;
async function flushConfirmaciones() {
  if (confirmacionesEnviando) return;
  confirmacionesEnviando = true;
  try {
    const cola = leerConfirmaciones();
    const doc = cuentasDoc();
    const accesos = (doc.config && doc.config.accesos) || {};
    const usuario = Object.keys(accesos).find((u) => accesos[u]);
    const base = String(process.env.MM_WORKER_URL || (doc.config && doc.config.worker_url) || '').replace(/\/+$/, '');
    if (!usuario || !base || !cola.events.length) return;
    const ahora = Date.now();
    let cambio = false;
    for (const ev of cola.events.slice()) {
      if (ev.proximo && ev.proximo > ahora) continue;
      if (ev.intentos >= 12) continue;
      try {
        const r = await httpJson(base + '/actualizaciones/confirmar', 'POST',
          { codigo: accesos[usuario], evento: ev }, 12000);
        if (r.status >= 200 && r.status < 300 && r.json && r.json.ok) {
          const i = cola.events.indexOf(ev);
          if (i >= 0) cola.events.splice(i, 1);
          cambio = true;
          continue;
        }
        if (r.status === 401 || r.status === 403) { ev.intentos = 12; cambio = true; continue; }
      } catch (_) {}
      ev.intentos = (ev.intentos || 0) + 1;
      ev.proximo = Date.now() + Math.min(6 * 3600 * 1000, 15000 * Math.pow(2, ev.intentos - 1));
      cambio = true;
    }
    if (cambio) writeJson(archivoConfirmaciones(), cola);
  } finally { confirmacionesEnviando = false; }
}

function revisarInstalacionPendiente() {
  const archivo = path.join(UPDATES_DIR, 'instalado-pendiente.json');
  const pend = readJson(archivo, null);
  if (!pend) return;
  if (pend.version === pkg.version) {
    try { encolarConfirmacion('instalado', pend, { sha256: pend.sha256 }); } catch (_) {}
    try { fs.unlinkSync(archivo); } catch (_) {}
  } else if (compararVersiones(pkg.version, pend.version) > 0) {
    try { fs.unlinkSync(archivo); } catch (_) {}
  }
}

/* ---------------- Autoactualizador portable ---------------- */

function updateStatus(state, percent, message) {
  try { if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send('mm-update-status', { state, percent, message }); } catch (_) {}
  try {
    if (mainWindow && !mainWindow.isDestroyed()) {
      if (state === 'descargando' || state === 'verificado') mainWindow.setProgressBar(Math.max(0.01, Math.min(1, (percent || 0) / 100)));
      else mainWindow.setProgressBar(-1);
    }
  } catch (_) {}
}

function scriptActualizador() {
  const ruta = path.join(UPDATES_DIR, 'aplicar-actualizacion.ps1');
  const ps = [
    'param([int]$ProcessId,[string]$Target,[string]$Download,[string]$Backup,[string]$Hash)',
    "$ErrorActionPreference='Stop'",
    'try { $p=Get-Process -Id $ProcessId -ErrorAction SilentlyContinue; if($p){ Wait-Process -Id $ProcessId -Timeout 120 -ErrorAction SilentlyContinue } } catch {}',
    'Start-Sleep -Milliseconds 900',
    'try {',
    '  $real=(Get-FileHash -Algorithm SHA256 -LiteralPath $Download).Hash.ToLower()',
    '  if($real -ne $Hash.ToLower()){ exit 3 }',
    '  if(Test-Path -LiteralPath $Target){ Copy-Item -LiteralPath $Target -Destination $Backup -Force }',
    '  Copy-Item -LiteralPath $Download -Destination $Target -Force',
    '  Start-Process -FilePath $Target',
    '} catch {',
    '  try { if(Test-Path -LiteralPath $Backup){ Copy-Item -LiteralPath $Backup -Destination $Target -Force } } catch {}',
    '  exit 4',
    '}',
  ].join('\r\n');
  fs.writeFileSync(ruta, '\ufeff' + ps, 'utf8');
  return ruta;
}

async function instalarActualizacion(manifest, asset, releaseAsset) {
  const tmp = path.join(UPDATES_DIR, asset.name + '.download');
  const final = path.join(UPDATES_DIR, asset.name);
  updateStatus('descargando', 0, 'Descargando la nueva versión…');
  try {
    await download(releaseAsset.browser_download_url, tmp, (received, total) => {
      const denom = total > 0 ? total : Math.max(asset.bytes || 1, 1);
      const pct = Math.min(100, received / denom * 100);
      updateStatus('descargando', pct, 'Descargando la nueva versión… ' + Math.round(pct) + '%');
    });
    const buf = fs.readFileSync(tmp);
    verificarAsset(buf, asset, 'La actualización');
    try { fs.renameSync(tmp, final); } catch (_) { fs.copyFileSync(tmp, final); try { fs.unlinkSync(tmp); } catch (_2) {} }
    encolarConfirmacion('verificado', manifest, asset);
    updateStatus('verificado', 100, 'Actualización verificada. Reiniciando…');
    const target = process.env.PORTABLE_EXECUTABLE_FILE || process.env.MM_UPDATE_TARGET || '';
    if (!target || !/\.exe$/i.test(target) || !fs.existsSync(target)) {
      throw new Error('Esta ejecución no es portable: no puedo reemplazar el EXE con seguridad.');
    }
    const ps = scriptActualizador();
    writeJson(path.join(UPDATES_DIR, 'instalado-pendiente.json'), {
      version: manifest.version, sha256: asset.sha256, edition: EDITION, asset: asset.name,
    });
    const shellExe = process.env.SystemRoot ? path.join(process.env.SystemRoot, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe') : 'powershell.exe';
    const proc = spawn(shellExe, [
      '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', ps,
      '-ProcessId', String(process.pid), '-Target', target, '-Download', final,
      '-Backup', target + '.anterior', '-Hash', asset.sha256,
    ], { detached: true, stdio: 'ignore', windowsHide: true });
    proc.unref();
    setTimeout(() => app.quit(), 600);
  } catch (e) {
    encolarConfirmacion('fallo', manifest, asset);
    updateStatus('fallo', 0, 'No se pudo actualizar: ' + e.message);
    try { dialog.showMessageBox(mainWindow, { type: 'error', title: APP_NAME, message: 'No se pudo instalar la actualización', detail: e.message, buttons: ['Cerrar'] }); } catch (_) {}
  }
}

async function checkAppUpdate() {
  if (IS_OFFLINE || appUpdateEnCurso) return;
  if (process.env.MM_UPDATES_DISABLED === '1') return;
  if (!app.isPackaged && process.env.MM_UPDATE_ALLOW_UNPACKED !== '1') return;
  appUpdateEnCurso = true;
  try {
    const encontrada = await buscarActualizacionApp();
    if (!encontrada) return;
    const { manifest, asset, releaseAsset } = encontrada;
    const r = await dialog.showMessageBox(mainWindow, {
      type: 'info', title: APP_NAME, message: 'Nueva versión ' + manifest.version + ' disponible',
      detail: (manifest.notes || 'Incluye mejoras y correcciones.') + '\n\nSe descarga y verifica la firma antes de instalarla. Tus datos de cuenta no se tocan.',
      buttons: ['Actualizar ahora', 'Más tarde'], defaultId: 0, cancelId: 1, noLink: true,
    });
    if (r.response !== 0) return;
    encolarConfirmacion('pendiente', manifest, asset);
    await instalarActualizacion(manifest, asset, releaseAsset);
  } catch (e) {
    console.warn('No se pudo consultar actualización:', e.message);
  } finally { appUpdateEnCurso = false; }
}

function createSplashWindow() {
  splash = new BrowserWindow({
    width: 800, height: 540, frame: false, resizable: false, show: false, backgroundColor: '#0b3bab',
    icon: ICON, title: APP_NAME,
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  splash.once('ready-to-show', () => { if (splash && !splash.isDestroyed()) splash.show(); });
  const q = { edition: EDITION };
  return splash.loadFile(path.join(UI_DIR, 'splash.html'), { query: q });
}

function installMainWindowGuards(win, localUrl) {
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) { shell.openExternal(url); }
    return { action: 'deny' };
  });
  win.webContents.on('will-navigate', (event, url) => {
    if (url.startsWith(localUrl)) return;
    event.preventDefault();
    if (/^https?:\/\//i.test(url)) shell.openExternal(url);
  });
  if (!IS_DEV) {
    win.webContents.on('before-input-event', (event, input) => {
      const key = String(input.key || '').toUpperCase();
      if (key === 'F12' || (input.control && input.shift && ['I', 'J', 'C'].includes(key)) || (input.control && key === 'U')) event.preventDefault();
    });
    win.webContents.on('devtools-opened', () => { if (!IS_DEV) win.webContents.closeDevTools(); });
  }
}

async function createMainWindow(localUrl) {
  mainWindow = new BrowserWindow({
    width: 1440, height: 950, minWidth: 1024, minHeight: 700, show: false, backgroundColor: '#f7f9fd',
    icon: ICON, title: APP_NAME, autoHideMenuBar: IS_DEV ? false : true,
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false },
  });
  installMainWindowGuards(mainWindow, localUrl);
  mainWindow.on('close', (event) => {
    if (app.isQuitting || saliendo) return;
    event.preventDefault();
    salirForzado();
  });
  mainWindow.on('closed', () => { mainWindow = null; });
  mainWindow.webContents.on('did-finish-load', () => {
    if (pendingDataNotify) {
      const payload = pendingDataNotify; pendingDataNotify = null;
      mainWindow.webContents.send('mm-data-updated', payload);
    }
  });
  await new Promise((resolve, reject) => {
    mainWindow.once('ready-to-show', resolve);
    mainWindow.webContents.once('did-fail-load', (_e, code, desc) => reject(new Error('No pude cargar la página local: ' + code + ' ' + desc)));
    sendProgress(94, 'Conectando tu cuenta...');
  mainWindow.loadURL(localUrl).catch(reject);
});
{
  const titulo = tituloVentana();
  mainWindow.setTitle(titulo);
  mainWindow.webContents.executeJavaScript('document.title = ' + JSON.stringify(titulo)).catch(() => {});
  mainWindow.webContents.on('page-title-updated', (event) => {
    event.preventDefault();
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.setTitle(titulo);
  });
  mainWindow.webContents.on('did-finish-load', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.executeJavaScript('document.title = ' + JSON.stringify(titulo)).catch(() => {});
      mainWindow.setTitle(titulo);
    }
  });
}
if (splash && !splash.isDestroyed()) splash.destroy();
  mainWindow.show();
  if (IS_DEV) {
    injectDeveloperButton();
    mainWindow.webContents.on('did-finish-load', injectDeveloperButton);
    setupDeveloperMenu();
  } else Menu.setApplicationMenu(null);
}

async function injectDeveloperButton() {
  if (!IS_DEV || !mainWindow || mainWindow.isDestroyed()) return;
  try {
    await mainWindow.webContents.executeJavaScript([
      "(function(){try{",
      "if(document.getElementById('mm-dev-open'))return;",
      "var b=document.createElement('button');b.id='mm-dev-open';b.type='button';b.textContent='🧰 Herramientas';",
      "b.title='Abrir panel de herramientas de MarketMax Developer';",
      "b.style.cssText='position:fixed;left:16px;bottom:16px;z-index:99999;border:0;border-radius:999px;padding:12px 16px;background:#102566;color:#fff;font:700 13px Segoe UI,sans-serif;box-shadow:0 8px 22px rgba(11,59,171,.35);cursor:pointer';",
      "b.addEventListener('click',function(){window.marketmaxDesktop && window.marketmaxDesktop.openDeveloperPanel();});",
      "document.body.appendChild(b);}catch(e){}})();"
    ].join('\n'));
  } catch (_) {}
}

function openToolWindow(name) {
  if (!IS_DEV) return;
  const files = {
    monitor: path.join(RES, 'developer-tools', 'monitor.html'),
    revisar: path.join(RES, 'developer-tools', 'revisar-productos.html'),
    invalidos: path.join(RES, 'developer-tools', 'revisar-invalidos.html'),
  };
  const file = files[name];
  if (!file || !fs.existsSync(file)) { dialog.showErrorBox('MarketMax Developer', 'No se encontró la herramienta solicitada.'); return; }
  const w = new BrowserWindow({ width: 1280, height: 900, show: false, icon: ICON, title: 'MarketMax Developer · ' + name,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true } });
  w.once('ready-to-show', () => w.show());
  w.loadFile(file).catch(() => {});
}
function openDeveloperPanel() {
  if (!IS_DEV) return;
  const w = new BrowserWindow({ width: 760, height: 640, show: false, icon: ICON, title: 'MarketMax Developer · Herramientas',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true } });
  w.once('ready-to-show', () => w.show());
  w.loadFile(path.join(UI_DIR, 'developer.html')).catch(() => {});
}
function setupDeveloperMenu() {
  const template = [
    { label: 'Archivo', submenu: [
      { label: 'Abrir carpeta de datos', click: () => shell.openPath(DATA_DIR) },
      { type: 'separator' }, { role: 'quit', label: 'Salir' },
    ] },
    { label: 'Herramientas', submenu: [
      { label: 'Panel de herramientas…', click: () => openDeveloperPanel() },
      { type: 'separator' },
      { label: 'Monitor de precios', click: () => openToolWindow('monitor') },
      { label: 'Revisar productos', click: () => openToolWindow('revisar') },
      { label: 'Revisar productos inválidos', click: () => openToolWindow('invalidos') },
      { type: 'separator' },
      { label: 'Herramientas de desarrollo', accelerator: 'F12', click: () => { if (mainWindow) mainWindow.webContents.toggleDevTools(); } },
      { label: 'Recargar interfaz', accelerator: 'CmdOrCtrl+R', click: () => { if (mainWindow) mainWindow.webContents.reload(); } },
    ] },
    { label: 'Ver', submenu: [{ role: 'togglefullscreen', label: 'Pantalla completa' }, { role: 'resetZoom', label: 'Zoom normal' }, { role: 'zoomIn', label: 'Acercar' }, { role: 'zoomOut', label: 'Alejar' }] },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
  ipcMain.on('mm-open-developer-panel', () => openDeveloperPanel());
  ipcMain.on('mm-open-tool', (_event, name) => {
    if (name === 'devtools') { if (mainWindow) mainWindow.webContents.toggleDevTools(); }
    else openToolWindow(String(name || ''));
  });
  ipcMain.on('mm-open-data-folder', () => shell.openPath(DATA_DIR));
}

async function bootstrap() {
  ensureBaseFiles();
  iniciarCatalogo();
  sendProgress(7, 'Preparando tu rincón de compras...');
  sendProgress(11, 'Abriendo tu cuenta...');
  const backendPromise = startBackend();
  sendProgress(15, 'Poniendo a punto los precios...');
  const localUrl = await startLocalServer();
  await createMainWindow(localUrl);
  sendProgress(100, '¡Listo para comparar!');
  // El servicio de cuentas sigue arrancando en paralelo; las llamadas de
  // sesión esperan solas. Comprar y comparar no necesita esperar al EXE.
  backendPromise.then((url) => {
    marcarBackendListo(url);
  }).catch((e) => {
    marcarBackendFallido(e);
    console.warn('Backend de cuentas no inició:', e.message);
  });
  // La ventana ya abrió con la caché local. La red trabaja en segundo plano
  // para que la app no dependa de GitHub para arrancar.
  try { revisarInstalacionPendiente(); } catch (_) {}
  setTimeout(() => { flushConfirmaciones().catch(() => {}); }, 2500);
  setTimeout(() => { programarOutbox(2500); }, 2500);
  const colaSync = setInterval(() => { flushOutbox().catch(() => {}); }, 120000);
  if (colaSync.unref) colaSync.unref();
actualizarDatosConReintento();
const refrescoDatos = setInterval(() => { actualizarDatosConReintento(); }, 15 * 60 * 1000);
if (refrescoDatos.unref) refrescoDatos.unref();
  let chequeoUpd = null;
  setTimeout(() => { chequeoUpd = setInterval(() => { checkAppUpdate().catch(() => {}); }, 6 * 3600 * 1000); if (chequeoUpd.unref) chequeoUpd.unref(); checkAppUpdate().catch(() => {}); }, 5000);
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) { if (mainWindow.isMinimized()) mainWindow.restore(); mainWindow.focus(); }
    else if (splash && !splash.isDestroyed()) splash.focus();
  });
  app.whenReady().then(async () => {
    app.setAppUserModelId(IS_DEV ? 'com.marketmax.developer' : 'com.marketmax.client');
    ipcMain.handle('mm-historial', async (_event, ean) => {
      try { return await historialDeEan(String(ean || '')); } catch (_) { return {}; }
    });
    ipcMain.on('mm-exit-app', () => salirForzado());
    try {
      session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
        callback(permission === 'clipboard-sanitized-write');
      });
    } catch (_) {}
    if (!acquireLock()) {
      dialog.showMessageBoxSync({ type: 'info', title: APP_NAME, message: 'Ya hay una edición de MarketMax abierta.', detail: 'Cerrá la otra ventana de MarketMax antes de abrir esta edición.' });
      app.quit();
      return;
    }
    try {
      await createSplashWindow();
      bootstrap().catch((e) => { console.error(e); sendSplashError(e && e.message ? e.message : String(e)); });
    } catch (e) {
      dialog.showErrorBox(APP_NAME, 'No se pudo iniciar: ' + (e.message || e));
      app.quit();
    }
  });
  app.on('before-quit', () => { app.isQuitting = true; stopCatalogServer(); stopBackend(); try { if (localServer) localServer.close(); } catch (_) {} releaseLock(); });
  app.on('window-all-closed', () => app.quit());
}
