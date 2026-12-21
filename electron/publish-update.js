'use strict';

/**
 * Genera `app-update.json` firmado con Ed25519 para publicarlo como asset del
 * Release. No sube nada ni imprime la clave privada.
 *
 * Uso:
 *   node electron/publish-update.js --dir dist/electron --version 1.1.0 \
 *        --notes "Mejoras" --key RUTA\a\ed25519-private.pem
 */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { updateSignature } = require('./updater');

function arg(nombre) {
  const i = process.argv.indexOf('--' + nombre);
  return i >= 0 ? process.argv[i + 1] : null;
}

const dir = path.resolve(arg('dir') || 'dist/electron');
const version = arg('version');
const keyFile = arg('key') || process.env.MM_UPDATE_KEY;
const notas = arg('notes') || 'Mejoras y correcciones de MarketMax.';
if (!version || !keyFile) {
  console.error('Faltan --version o --key (o MM_UPDATE_KEY).');
  process.exit(1);
}
function sha256(file) { return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'); }
function asset(nombre) {
  const file = path.join(dir, nombre);
  if (!fs.existsSync(file)) throw new Error('No existe ' + file);
  return { name: nombre, sha256: sha256(file), bytes: fs.statSync(file).size };
}

const clientName = `MarketMax-${version}-portable.exe`;
const developerName = `MarketMax-Developer-${version}-portable.exe`;
const payload = {
  schema: 1,
  version,
  published_at: new Date().toISOString(),
  min_app_version: '1.0.0',
  notes: notas,
  assets: { client: asset(clientName), developer: asset(developerName) },
};
const key = crypto.createPrivateKey(fs.readFileSync(keyFile));
payload.signature = updateSignature(payload, key);
const salida = path.join(dir, 'app-update.json');
fs.writeFileSync(salida, JSON.stringify(payload, null, 2) + '\n', 'utf8');
console.log('Firmado:', salida);
console.log('Cliente:', clientName, payload.assets.client.bytes, payload.assets.client.sha256);
console.log('Developer:', developerName, payload.assets.developer.bytes, payload.assets.developer.sha256);
