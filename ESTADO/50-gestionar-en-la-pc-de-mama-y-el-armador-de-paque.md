## 50. Gestionar en la PC de mamá y el armador de paquetes (11/12)

### Gestionar en modo local

En el paquete estático no hay servidor, así que **todas** las rutas de gestionar
contestaban "no disponible". Se implementaron en `modo-local.js`, guardando en
`localStorage` igual que los favoritos:

| Qué | Clave |
|---|---|
| Productos y precios manuales | `mm_local_manuales` |
| Locales propios | `mm_local_locales` |
| Los 3 switches | `mm_local_config` |

Las mismas reglas que el servidor: un producto del catálogo va **solo** en un
local propio, el precio solo acepta números, no se carga dos veces el mismo
producto en el mismo local.

**Probado en el navegador contra el `.exe` real:** el adaptador conoce las
rutas de Gestionar y crear un local funciona.

### `armar_paquete.py` — un solo comando

Antes había que acordarse de **dos** cosas en orden (`build_paquete.py` y
`build_exe_cliente.py`) y juntarlas a mano. Si la página cambiaba y no se
rearmaba el paquete, la PC de mamá seguía con el adaptador viejo.

```
python armar_paquete.py            # o doble clic en armar_paquete.bat
```

1. Lee la versión actual (página, adaptador, base, commit).
2. Arma el paquete de datos.
3. Compila el `.exe`.
4. Deja `dist\paquete\` y `dist\MarketMax-para-mama.zip`.
5. **Verifica abriéndolo de verdad** (18 comprobaciones).

```
--sin-exe        usa el .exe que ya está
--publicar       además lo sube al Release del día
--verificar      solo verifica lo ya armado
--sin-verificar  arma sin abrir el .exe
```

Sale con código 1 si algo falla: sirve para un `.bat` o para Actions.

### Los cuatro errores que encontró la propia verificación

**1. El paquete llevaba los locales de las pruebas.** `build_paquete.py` manda
los perfiles de todos los usuarios y `stores` completo. Había **14 usuarios de
prueba** y 8 locales "Dietetica del Barrio" en la base real. Se limpiaron con
`utils\limpiar_pruebas.py` (nuevo) y la verificación ahora **falla** si aparece
un `loc_` en el paquete. Quedaron solo `raderlycampos` y `juanserra`.

**2. La verificación pedía rutas que el `.exe` no sirve.** El `.exe` solo
entrega `/`, `/index.html`, `/datos.json` y `/modo-local.js`. **No** sirve
`/api/*`: esas las contesta `modo-local.js` **dentro del navegador**. Pedirlas
por HTTP da 404 aunque la página ande perfecto. Ahora se prueba en un navegador
de verdad.

**3. Un `MarketMax.exe` que quedó abierto envenenaba todo.** Si uno queda vivo,
el nuevo arranca con "MarketMax ya estaba abierto", **no baja el paquete**, y
`/api/stats` contesta `total: 0`. Se veía como "el paquete salió vacío". Pasó
porque la verificación anterior se cortó por una excepción sin cerrar el
proceso. Ahora `matar_marketmax()` corre al empezar y en un `finally`.

**4. El `.exe` baja el paquete de GitHub, no del disco.** Con la caché vacía
bajaba el Release (3,0 MB, el viejo) en vez del zip armado (4,3 MB).
La prueba daba "paquete viejo" con razón. Ahora:
- `_comparar_con_release()` avisa si el Release no coincide con lo armado.
- La verificación **descomprime el zip recién armado** en la caché, así prueba
  lo que se va a mandar y no lo que hay publicado.

### La migración del paquete

**Antes** el Release `datos-2026-12-11` tenía 3.107.232 bytes (paquete viejo).
**Ahora** tiene **4.558.080 bytes**, con el adaptador de 33.114 bytes.

Verificado bajándolo como lo hace mamá, desde una caché vacía:

```
api/stats: {"total": 50323, "updated_at": "2026-12-11", "modo": "local"}
modo-local.js   33.114 bytes   (conoce Gestionar: sí)
version.json    fecha=2026-12-11  productos=50323
```

### Ojo con los usuarios de prueba

Las suites crean usuarios reales en la base. Antes de armar un paquete:

```powershell
python utils\limpiar_pruebas.py          # muestra qué borraría
python utils\limpiar_pruebas.py --si     # lo borra
```

Borra **solo** nombres de prueba sin grupo (`sw#####`, `diag…`,
`pruebagestionar…`, etc.) y nunca a los del grupo de la casa.

---
