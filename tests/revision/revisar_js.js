// Extrae el bloque <script> de index.html y comprueba que parsea sin errores.
// Un `const` duplicado en el mismo alcance no rompe la sintaxis, rompe la
// ejecucion: por eso ademas se buscan duplicados declarados con const/let
// dentro de la misma funcion.
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync('D:/Escritorio/MARKETMAX/app/public/index.html', 'utf8');
const scripts = [...html.matchAll(/<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/g)]
  .map(m => m[1]);

console.log(`bloques <script> inline: ${scripts.length}`);
let errores = 0;
scripts.forEach((src, i) => {
  try {
    new vm.Script(src, { filename: `script${i}.js` });
    console.log(`  bloque ${i}: sintaxis OK (${src.length} bytes)`);
  } catch (e) {
    errores++;
    console.log(`  bloque ${i}: ERROR -> ${e.message}`);
  }
});

// Buscar const/let duplicados en el mismo nivel de indentacion
const todo = scripts.join('\n');
const decl = [...todo.matchAll(/^(\s*)(const|let)\s+([A-Za-z_$][\w$]*)/gm)];
const porNivel = {};
for (const [, esp, tipo, nombre] of decl) {
  const k = `${esp.length}|${nombre}`;
  (porNivel[k] = porNivel[k] || []).push(`${tipo} ${nombre}`);
}
let dup = 0;
for (const [k, v] of Object.entries(porNivel)) {
  if (v.length > 1) {
    dup++;
    const [ind, nombre] = k.split('|');
    console.log(`  DUPLICADO nivel ${ind}: ${nombre} x${v.length}`);
  }
}
console.log(`\ndeclaraciones duplicadas: ${dup}`);
process.exit(errores || dup ? 1 : 0);
