// Prueba del algoritmo de conflicto con los datos reales del Silisur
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

function nombreDesdeLink(link) {
  if (!link) return '';
  let partes = String(link).replace(/\/+$/, '').split('/').filter(Boolean);
  if (partes.length && /^p$/i.test(partes[partes.length - 1])) partes.pop();
  const slug = partes[partes.length - 1] || '';
  if (!slug) return '';
  const limpio = slug.replace(/-[0-9a-z]+$/i, '').replace(/-/g, ' ');
  if (!/[a-z]{3,}/i.test(limpio)) return '';
  return limpio;
}

const filas = [
  { store_id: 'vea', price: 12490, link: 'https://www.vea.com.ar/shampoo-lava-coche-silisur-siliconado-manzana-x-600cc/p' },
  { store_id: 'coto', price: 6039.2, link: null },
  { store_id: 'jumbo', price: 12499, link: 'https://www.jumbo.com.ar/shampoo-lava-coche-silisur-siliconado-manzana-x-600cc/p' },
  { store_id: 'carrefour', price: 4975.96, link: 'https://www.carrefour.com.ar/lava-autos-silisur-con-silicona-600-cc/p' },
];

for (const f of filas) {
  const n = nombreDesdeLink(f.link);
  const w = palabrasClave(n);
  console.log(`${f.store_id.padEnd(10)} $${f.price} -> "${n}"`);
  console.log(`           palabras: ${[...w].join(' ')}`);
}

console.log('\n--- comparaciones ---');
const nombres = filas.map(f => ({ sid: f.store_id, n: nombreDesdeLink(f.link), p: f.price }))
  .filter(x => x.n);
for (let i = 0; i < nombres.length; i++) {
  for (let j = i + 1; j < nombres.length; j++) {
    const a = nombres[i], b = nombres[j];
    const wa = palabrasClave(a.n), wb = palabrasClave(b.n);
    let comunes = 0;
    for (const p of wa) if (wb.has(p)) comunes++;
    const ratio = comunes / Math.min(wa.size, wb.size);
    const dif = Math.abs(a.p - b.p) / Math.max(a.p, b.p);
    console.log(`${a.sid} vs ${b.sid}: ratio=${ratio.toFixed(2)} difPrecio=${(dif*100).toFixed(0)}%`);
  }
}
