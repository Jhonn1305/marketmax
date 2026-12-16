## 24. MarketMax en la PC de mama (sin servidor, sin túnel)

### El problema que resuelve

Hasta acá la pagina vivia detras de un túnel de Cloudflare que cambiaba de URL
todos los días y dependía de que la PC con el servidor estuviera prendida **y en
la misma red**. Con este modo, la PC de mama tiene todo lo que necesita y no
depende de nada.

### Cómo funciona

```
VOS (08:00, paso [4/5] de actualizar.bat)
  utils\build_paquete.py --publicar
    → dist\marketmax-paquete.zip  (3,3 MB)
    → GitHub Release  tag "datos-AAAA-MM-DD"

MAMA (doble clic en cliente\MarketMax.bat)
  1. pregunta a la API de GitHub cual es el ultimo release "datos-*"
  2. si ya lo tiene (version.json), NO baja nada
  3. si hay nuevo, baja el zip y lo descomprime en %LOCALAPPDATA%\MarketMax
  4. fusiona el historial viejo con el nuevo (el pasado no se pierde)
  5. levanta un mini-servidor en 127.0.0.1:3000 y abre el navegador
```

### Por qué hay un mini-servidor

Un HTML abierto como archivo (`file://`) **no puede leer un JSON con fetch**:
el navegador lo bloquea por seguridad. Con un servidor en `127.0.0.1` sí puede.
Son dos rutas (`/`, `/datos.json`) más `/api/stats` y `/api/version`. No hay
base de datos ni lógica: solo sirve archivos.

### El paquete

| Archivo | Qué es |
|---|---|
| `datos.json` | 29,9 MB sin comprimir: productos, precios, historial (120 días), perfiles |
| `index.html` | La misma pagina de siempre |
| `modo-local.js` | El adaptador que hace que esa pagina lea `datos.json` |
| `version.json` | Sello con la fecha y el `perfil_preferido` |

**Lo que NO viaja:** la base SQLite, los catálogos JSONL, el historial completo.
Eso queda en la máquina que scrapea.

### El adaptador (`app\public\modo-local.js`)

Intercepta `window.fetch` una sola vez. Si la URL es de la API conocida,
responde desde `datos.json`; si no, deja pasar. Se carga **solo** cuando no hay
servidor Node: el `index.html` pregunta `/api/stats` y, si no dice
`modo:"local"`, no lo carga.

**Tiene que cargarse de forma SINCRÓNICA antes del script principal.** El
script principal arranca apenas se parsea y hace sus fetch de inmediato; si el
adaptador se carcargaba después (con `createElement('script')`), esas primeras
llamadas salían y recibían 404. La solución fue `document.write` en un script
inline antes del principal.

### Lo que sigue funcionando igual

Tabla, búsqueda (texto y **EAN**), las cuatro vistas, filtros de súper,
categorías, favoritos, listas del inventario, campanita, "Ver más" con el
gráfico y el historial.

### Lo que NO funciona sin servidor (y se dice, no se simula)

| Función | Qué pasa |
|---|---|
| Carrito real | Responde 503 con el motivo. Los precios son del último paquete |
| Producto manual / reporte | 503 con el motivo |
| Certificación SEPA | Devuelve vacío: no hay contra qué certificar |
| Login | No hace falta: el perfil viene en el paquete |

Los cambios que hace la persona (favoritos, listas, campanita) se guardan en
`localStorage`. Todavía **no vuelven al repo**: ver "Pendiente".

### Bugs que aparecieron armándolo

1. **`.for is not iterable`**: `/api/categories` devuelve `[[nombre, cantidad],
   ...]` y el adaptador devolvía `{name, count}`. La pagina no cargaba
   categorías y se quedaba en blanco.
2. **La pantalla de ingreso tapaba todo**: sin token, el script principal abre
   el login y no deja tocar nada. En modo local el token se siembra **antes**,
   en el mismo script que carga el adaptador.
3. **El perfil abría vacío**: elegía el primer usuario del paquete
   (`juanserra`, sin favoritos) en vez del que tiene datos. Ahora
   `build_paquete.py` escribe `perfil_preferido` con el de más listas.
4. **Los favoritos no se sembraban**: `localStorage.getItem(K_FAV) === null`
   no sirve como "primera vez" (la pagina ya había guardado `{}`). Se usa una
   marca aparte, `mm_local_sembrado`.
5. **La columna MENOR PRECIO salía en "-"**: faltaba `winner` en la respuesta.
   Y la DIFERENCIA comparaba contra el siguiente súper en vez de contra el más
   caro (el servidor usa el máximo).

### Verificado (`tests\revision\probar_pc_mama.py`)

Descomprime el paquete en una carpeta limpia, levanta el mini-servidor en un
puerto aparte y prueba la pagina como la vería mama:

```
estado inicial: modo local, 50 filas, "28.487 productos · 9.489 comparables"
busqueda 'leche': 505 resultados
busqueda por EAN: 1 resultado, "Leche Uat Nutrilon 3 200 Ml"
vista Caidas: 17.458
inventario: Favoritos con 13 items
favoritos en localStorage: 13 -> 14 (se guarda local)
errores de consola: ninguno

  OK  modo local activo        OK  busqueda por EAN
  OK  tabla con filas          OK  vista Caidas
  OK  busqueda funciona        OK  inventario con listas
  OK  favorito se guarda local
RESULTADO: TODO OK
```

Caso puntual con diferencia real de precio (`7791293051635`, el mismo en el que
se midió la DIFERENCIA en la web): fila `$1.292 · 2 opciones · -84%`. Igual que
con servidor.

Captura: `tests\revision\pc_mama.png`.

### Cómo la usa mama

1. Copiar la carpeta `cliente\` (los dos archivos: `MarketMax.bat` y
   `marketmax.py`) a su PC.
2. Doble clic en `MarketMax.bat`.
3. La primera vez baja el paquete (~3 MB) y abre la pagina. Después, si no hay
   datos nuevos, abre al instante.

### Pendiente

- **Los cambios no vuelven.** Lo que mama marca queda en su `localStorage`. Para
  que viaje al repo hace falta el paso de subida con un token acotado a una
  rama (`perfil-mama`). Ese es el paso siguiente.
- **Requiere Python en su PC.** El `.exe` de `exe\` no sirve para esto: es el
  viejo lanzador del servidor. Envolver `marketmax.py` en un exe (con
  PyInstaller) queda para cuando ya funcione a mano.

### Avisos amarillos en VS Code

`build_paquete.py` funciona igual en **Python 3.14 y 3.15** (probado con los
dos: mismo resultado). Los subrayados de VS Code son del analizador de tipos,
no errores de ejecución. Se limpiaron los reales:

| Archivo | Qué tenía |
|---|---|
| `utils\build_paquete.py` | `import gzip` sin usar; docstring con `\b` (W605) |
| `cliente\marketmax.py` | `import re` y `import shutil` sin usar; docstring con `\b` |
| `utils\avisos_diarios.py` | dos líneas de más de 100 caracteres |
| `utils\crear_tablas_alertas.py` | una línea de 118 caracteres |

Los docstrings que mencionan rutas con `\` pasaron a **raw** (`r"""..."""`):
sin la `r`, Python interpreta `\b` como un carácter de control y avisa con
W605. Es la causa más común de amarillo en este proyecto.

**Comprobación:** un detector propio (`ast`) confirma que no quedan imports sin
usar, que no hay líneas de más de 100 caracteres y que todo compila con
`py_compile` en 3.14 y 3.15.

### El repo tiene que ser PÚBLICO (o la PC de mama no puede bajar nada)

Síntoma en la PC de destino:

```
[1/2] Buscando datos nuevos...
  no pude consultar GitHub: HTTP Error 404: Not Found
  no encontre paquetes publicados
  No hay datos para mostrar y no pude bajar ninguno.
```

**Causa:** `github.com/Jhonn1305/marketmax` es **privado**. Para un anónimo, la
API de GitHub responde 404 tanto si el repo no existe como si es privado, así
que el cliente no puede distinguirlos. Los releases de un repo privado tampoco
son descargables sin credenciales, así que el paquete viaja pero nadie sin
permiso lo alcanza.

**Solución:** pasar el repo a público una sola vez.

    GitHub → el repo → Settings → General → abajo, "Danger Zone"
    → "Change repository visibility" → "Make public"

**Antes de publicar** se auditó qué se hace público:

| Se publica | Riesgo |
|---|---|
| Código (scrapers, servidor, frontend) | Ninguno: no hay credenciales |
| Catálogos JSONL e historial de precios | Nombres y precios de productos de supermercado |
| `monitor/` (monitor.html, precios_base.json) | Precios y nombres de productos |

Verificado con `git grep` sobre lo versionado: **cero** JWTs (`eyJhbGciOiJ`),
**cero** claves privadas, **cero** tokens de bot. Las sesiones
(`jumbo_session.json`, `carrefour_sesion.json`) y los `config.txt` ya estaban
fuera del repo desde la sección 19.

**Alternativa si se quiere mantener privado:** un token de solo lectura
cargado en la PC de destino. Cuesta un paso manual por cada rotación del token,
y el cliente tendría que mandar `Authorization` en cada descarga.

### La publicación no usa `gh`

`gh` no está instalado en esta PC. `build_paquete.py --publicar` habla con la
**API REST** y saca el token de `git credential fill` para `github.com`: es la
misma credencial que ya usa el push diario, así que si el respaldo funciona,
la publicación también. El token nunca se imprime ni se guarda.

### Publicado y verificado (8/12)

El repo se pasó a público desde GitHub (la API no permite cambiar la
visibilidad con un token).

```
python utils\build_paquete.py --publicar
  productos: 33.854 | precios: 51.003 | paquete: 3,5 MB
  publicando release datos-2026-12-07 ...
  [OK] publicado: marketmax-paquete.zip (3.5 MB)
```

Comprobado **sin credenciales**, como lo hace la PC de mama:

| Prueba | Resultado |
|---|---|
| `GET /repos/.../releases` sin token | 200, v1 release `datos-2026-12-07`, 1 asset |
| Descarga del asset | HTTP 200, 3,5 MB |
| Cliente en carpeta **vacía** | `bajando datos-2026-12-07` → `3.5 MB recibidos` → `actualizado` |
| Segunda corrida | `ya tenés los datos del 2026-12-07` → `al_dia` (no baja nada) |

Y la página ya abierta con esos datos bajados:

```
modo local · 50 filas · "33.854 productos · 10.094 comparables · Actualizado: 2026-12-07"
búsqueda leche: 548 | inventario: Favoritos con 13 items | errores: ninguno
```

Captura: `tests\revision\pc_mama.png`.

### Bug: el `[AVISO]` del paquete nunca salía

En `actualizar.bat` el paso [4/5] era:

```bat
"%PY%" build_paquete.py --publicar 2>&1 | "%PY%" duplicar.py "%SALIDA%"
if errorlevel 1 ( ... )
```

En **cmd, un pipe devuelve el código del ÚLTIMO comando** (`duplicar.py`), no el
de Python. Comprobado: `exit /b 5 | findstr` deja `errorlevel` en **0**. La
falla de publicación pasaba como éxito y el aviso nunca aparecía.

Además `main()` llamaba a `publicar(version)` y devolvía `0` siempre. Y `False`
como código de salida no sirve: **`bool` es subclase de `int` y `False` vale
0**. Los dos arreglados:

```bat
"%PY%" build_paquete.py --publicar >> "%SALIDA%" 2>&1
set "PAQUETE_CODIGO=%ERRORLEVEL%"
if not "%PAQUETE_CODIGO%"=="0" ( ... AVISO ... ) else ( ... OK ... )
```

Verificado con un `.bat` aislado que reproduce la misma lógica:

```
=== caso: exito ===  [OK] paquete publicado en GitHub Releases.
=== caso: falla ===  [AVISO] no se pudo generar o publicar el paquete (codigo 1).
```

### Basura de Python en el repo

Había **8 archivos `.pyc` versionados** en `CARREFOUR/`, `cliente/` y `utils/`.
La regla del `.gitignore` cubría solo `tests/**/__pycache__/`. Como cada
corrida de Python reescribe esos archivos (y cambia de nombre según la versión:
`cpython-314` vs `cpython-315`), aparecían como "modificados" en GitHub Desktop
todos los días.

Arreglado: regla global `__pycache__/` + `*.pyc`, y sacados del índice con
`git rm --cached`. También se dejó de versionar `dist/` (el zip de 3,5 MB que se
regenera en cada actualización: el que importa es el del Release).

**Efecto secundario bueno:** el commit diario baja de ~10 archivos a los que de
verdad cambian (catálogos e historial).

### Double check del 8/12

| Prueba | Resultado |
|---|---|
| `build_paquete.py --publicar` (1ª vez) | `[OK] publicado` |
| Misma corrida otra vez | `reemplazando el asset del mismo dia` → `[OK]` |
| Código de salida con falla (sin credencial) | **1** |
| Código de salida con éxito | **0** |
| Paso [4/5] aislado: éxito / falla | `[OK]` / `[AVISO] codigo 1` |
| PC vacía → descarga → abre | 3,5 MB, `actualizado`, 33.854 productos |
| Segunda apertura | `al_dia`, no baja nada |
| Borrando `version.json` (simula día nuevo) | baja, **fusiona el historial** sin perder pasado |
| Búsqueda / inventario / consola | 548 / 13 items / sin errores |

---
