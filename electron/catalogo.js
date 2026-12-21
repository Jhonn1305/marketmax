'use strict';

const crypto = require('crypto');

function sha256(buf) {
  return crypto.createHash('sha256').update(buf).digest('hex');
}

function assetMap(release) {
  const out = Object.create(null);
  for (const a of (release && release.assets) || []) {
    if (a && a.name && a.browser_download_url) out[a.name] = a;
  }
  return out;
}

function parseJsonBuffer(buf, label) {
  try { return JSON.parse(buf.toString('utf8')); }
  catch (e) { throw new Error((label || 'JSON') + ' llegó dañado: ' + e.message); }
}

/** Aplica un delta E2 (productos + precios + bajas + metadatos) a una copia. */
function aplicarDelta(actual, delta) {
  if (!actual || !Array.isArray(actual.productos)) throw new Error('Catálogo actual inválido');
  if (!delta || delta.schema !== 2 || !delta.set || !Array.isArray(delta.remove)) {
    throw new Error('Delta de catálogo inválido');
  }
  const productos = actual.productos.slice();
  const precios = Object.assign({}, actual.precios || {});
  const indice = new Map();
  productos.forEach((p, i) => indice.set(String(p.ean), i));

  for (const ean of delta.remove) {
    const k = String(ean);
    const i = indice.get(k);
    if (i !== undefined) {
      const ultimo = productos.length - 1;
      productos[i] = productos[ultimo];
      productos.pop();
      indice.delete(k);
      if (i !== ultimo) indice.set(String(productos[i].ean), i);
    }
    delete precios[k];
  }

  for (const [ean, cambio] of Object.entries(delta.set)) {
    if (!cambio || !cambio.product || !cambio.precios) continue;
    const k = String(ean);
    const i = indice.get(k);
    if (i !== undefined) productos[i] = cambio.product;
    else { indice.set(k, productos.length); productos.push(cambio.product); }
    precios[k] = cambio.precios;
  }

  const nuevo = Object.assign({}, actual, delta.meta || {}, {
    schema: 2,
    productos,
    precios,
  });
  delete nuevo.historial;
  nuevo.catalogo_version = delta.to_version;
  if (!Array.isArray(nuevo.productos) || nuevo.catalogo_version !== delta.to_version) {
    throw new Error('El delta produjo un catálogo inconsistente');
  }
  return nuevo;
}

/** Verifica el SHA-256 de un asset antes de descomprimir o ejecutar nada. */
function verificarAsset(buffer, asset, etiqueta) {
  if (!asset || !asset.sha256) throw new Error('Falta el SHA-256 de ' + (etiqueta || 'el archivo'));
  if (buffer.length !== Number(asset.bytes)) {
    throw new Error((etiqueta || 'El archivo') + ' tiene un tamaño inesperado');
  }
  const real = sha256(buffer);
  if (real !== String(asset.sha256).toLowerCase()) {
    throw new Error((etiqueta || 'El archivo') + ' no coincide con su SHA-256');
  }
  return real;
}

module.exports = { sha256, assetMap, parseJsonBuffer, aplicarDelta, verificarAsset };
