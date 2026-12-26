# 37 — Matching cross-store sin código de barras (1.3.8)

> 1.3.8 corrige el corte de subcategorías de Explorar. La segunda parte es opinion/plan: no hay matcher implementado.

## Arreglo 1.3.8

- El problema no era el ancho del texto: la lista `.mm-explorar-lista` no tenía `flex:1; min-height:0`
  y las tarjetas se encogían verticalmente hasta quedar cortadas.
- Se agregó `flex:1 1 auto; min-height:0` a la lista, `flex:0 0 auto` a cada grupo y a las cabeceras;
  ahora la lista scrollea.
- Prueba con 13 grupos reales / 900 categorías: 6.942 px de contenido en 855 px visibles; 0 grupos aplastados;
  `scrollTop` llega a 6087. Captura revisada.

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.8 | `dist/electron/MarketMax-1.3.8-portable.exe` | 119.194.399 | `b8829db5c42231d060b7c2326895951feaac6ee878ab2ab23e022ce397358ea5` |
| Developer 1.3.8 | `dist/electron/MarketMax-Developer-1.3.8-portable.exe` | 121.117.513 | `ebe81cddc8ec6b19c1660e6bf949d07a89114a3583fd78bbe95d47bb449cdc2f` |

## Opinión: sí hace falta identidad sin EAN, pero no empezar por fuzzy

El problema no es "comparar strings". Es **resolver si dos ofertas son el mismo producto comparable**.
Un fuzzy match global sobre 234k productos de Fravega o el marketplace de Mercado Libre va a generar
falsos positivos, y un falso positivo es peor que no comparar.

Mi propuesta: **identidad canónica por atributos + bloqueo + score conservador + revisión humana**.

### 1. Modelo de datos

- `producto_canonico`: id interno, marca normalizada, tipo de producto, linea, etapa/variante, sabor,
  tamano/medida, pack, presentacion, atributos libres.
- `oferta_tienda`: tienda, sku/store id, nombre crudo, url, precio, stock, imagen, EAN/GTIN si existe,
  `canonical_id`, `match_estado` (`auto`, `revision`, `rechazado`), score y evidencia.
- El EAN deja de ser la clave universal: es un atributo fuerte y opcional. Productos sin EAN reciben id interno.

### 2. Normalizar atributos, no solo el texto

Antes de comparar:

- minusculas, sin tildes, sin puntuacion, espacios colapsados;
- unidades canonicas: ml, l, g, kg, cc; separar tamano del nombre;
- pack: `x3`, `pack 3`, `3 unid` = multiplicador;
- marca: diccionario de alias (Sancor/SanCor, La Serenísima/La Serenisima, etc.);
- variante critica: etapa 1/2/3, sabor, color, talle, `zero`, `light`, `integral`, `sin TACC`, `deslactosada`, `sin sal`;
- palabras vacias: `de`, `con`, `para`, `el`, `la`, `un`, `x` (pero conservar si cambian el producto: `sin`, `con`, `zero`).

**Ejemplo bueno:** "Leche Sancor Bebe 2 Advanced 200 Ml" y "SANCOR BEBE 2 ADVANCED X 200ML"
comparten marca Sancor, linea Bebe Advanced, etapa 2, 200 ml.

**Negativos duros:** Bebe 1 vs Bebe 2; 200 ml vs 800 g; pack x2 vs unidad; Coca Zero vs Coca regular.
Esos tokens no se pueden "corregir" ni borrar.

### 3. Bloqueo antes de comparar

No generar todos los pares. Bloquear por:

- misma marca normalizada o alias conocido;
- misma categoria funcional (lacteo infantil, gaseosa, smartphone...);
- misma medida/unidad normalizada;
- mismo tipo de producto.

Dentro del bloque, candidatos con indice invertido/trigram/BM25 offline. Para 234k ofertas el costo
es manejable; para Mercado Libre, solo se consideran ofertas de la misma publicacion/modelo.

### 4. Scoring y decision

- EAN/GTIN igual: match automatico.
- Firma canonica exacta (marca + tipo + medida + variante + pack): automatico.
- Si falta atributo: score con tokens + trigramas + margen sobre el segundo candidato.
- **Rechazo duro** si difiere cualquiera de: etapa, tamano, pack, sabor, color, talle, modelo, `zero`, `sin TACC`.
- Auto solo con umbral alto y margen claro. Si hay duda: `revision`, no comparar hasta confirmar.
- Guardar score, candidatos y evidencia para auditar.

### 5. Distancia QWERTY y errores

Sirven, pero como **desempate**, no como base:

- `Damerau-Levenshtein`/OSA a nivel token o marca para una letra cambiada, faltante o transpuesta;
- matriz de vecinos QWERTY (a/s, q/w, etc.) y confusiones de tildes/ñ;
- normalizar primero; aplicar solo si el bloque y la medida ya coinciden.

Un nombre de tienda puede venir con abreviaturas, distinto orden, errores de OCR o faltantes de palabras;
la distancia de teclado no cubre esos casos. Por eso primero atributos y tokens, despues distancia.
No hace falta un LLM para cada par; a esta escala conviene deterministico y auditable.

### 6. Revision y validacion

- Tabla `match_revision` para pares dudosos: aprobar/rechazar, con usuario/fecha.
- Medir precision sobre una muestra etiquetada a mano (200-500 pares) **antes** de publicar matches.
- Empezar con precision muy alta y cobertura baja; ampliar reglas despues.
- Cambios de reglas versionados; poder revertir un lote de matches.

### 7. Aplicado a Fravega / Mercado Libre

- **Fravega:** muchos productos tienen EAN/modelo; usarlo cuando exista. Variantes por modelo, capacidad,
  color y talle; no perder esos atributos.
- **Mercado Libre:** es marketplace; una publicacion puede tener multiples sellers. Modelar `publicacion`
  y `oferta/seller`, no una tienda unica. El precio relevante es el de la oferta con envio a Mendoza;
  misma publicacion = mismo producto.
- Antes de integrar: extraer muestra de 500-1000 productos y medir % con EAN, calidad de titulos,
  modelos, variantes y categoria.
- Arrancar en modo sombra: matching y revision sin publicar comparaciones; activar solo lo verificado.

### Lo que yo no haria

- No comparar todos contra todos por similitud de nombre.
- No usar embeddings o un LLM como unica fuente de verdad.
- No borrar tokens de variante/tamano para "mejorar" el score.
- No mostrar una comparacion dudosa como si fuera el mismo producto.
- No agregar Fravega/Mercado Libre al comparador antes de tener este modelo: primero datos, matching,
  revision y validacion.
