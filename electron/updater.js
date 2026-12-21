'use strict';

const crypto = require('crypto');

// Clave pública de edición. La privada nunca se incluye en el proyecto ni en
// los EXE; se entrega aparte a quien publica actualizaciones.
const UPDATE_PUBLIC_KEY = 'MCowBQYDK2VwAyEArXP4uRmHNrW4cLoHI6B8iCLCI224JERShRseQqWU7Ns=';

function stableStringify(value) {
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(stableStringify).join(',') + ']';
  return '{' + Object.keys(value).sort().map((k) => JSON.stringify(k) + ':' + stableStringify(value[k])).join(',') + '}';
}

function updateSignature(manifest, privateKey) {
  const payload = Object.assign({}, manifest);
  delete payload.signature;
  const data = Buffer.from(stableStringify(payload), 'utf8');
  return crypto.sign(null, data, privateKey).toString('base64');
}

function verifyUpdateManifest(manifest, publicKeyB64) {
  if (!manifest || manifest.schema !== 1 || typeof manifest.signature !== 'string') {
    throw new Error('Manifiesto de actualización inválido');
  }
  const payload = Object.assign({}, manifest);
  delete payload.signature;
  const data = Buffer.from(stableStringify(payload), 'utf8');
  const key = crypto.createPublicKey({ key: Buffer.from(publicKeyB64 || UPDATE_PUBLIC_KEY, 'base64'), format: 'der', type: 'spki' });
  const ok = crypto.verify(null, data, key, Buffer.from(manifest.signature, 'base64'));
  if (!ok) throw new Error('La firma de la actualización no coincide');
  return payload;
}

function parseVersion(v) {
  const m = String(v || '').replace(/^v/, '').match(/^(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$/);
  return m ? m.slice(1).map(Number) : null;
}

function compararVersiones(a, b) {
  const pa = parseVersion(a), pb = parseVersion(b);
  if (!pa || !pb) return 0;
  for (let i = 0; i < 3; i++) if (pa[i] !== pb[i]) return pa[i] > pb[i] ? 1 : -1;
  return 0;
}

function assetDeEdicion(manifest, edition) {
  const key = edition === 'developer' ? 'developer' : 'client';
  const a = manifest && manifest.assets && manifest.assets[key];
  if (!a || !a.name || !a.sha256 || !a.bytes) return null;
  if (!/^[A-Za-z0-9._-]+\.exe$/.test(a.name)) return null;
  return a;
}

module.exports = {
  UPDATE_PUBLIC_KEY, stableStringify, updateSignature, verifyUpdateManifest,
  parseVersion, compararVersiones, assetDeEdicion,
};
