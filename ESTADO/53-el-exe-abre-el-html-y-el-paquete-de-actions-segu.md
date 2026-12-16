## 53. El `.exe` abre el `.html`, y el paquete de Actions seguía vacío (13/12)

### Lo que se pidió

1. Que el `MarketMax.exe` abra el `MarketMax.html` (un solo ícono, el que ella
   ya conoce) en vez de levantar un servidor en el puerto 3000.
2. Poder borrar la carpeta vieja `D:\Escritorio\MarketMax-para-mama` para
   descomprimir la nueva. Windows no dejaba.

### 1. El `.exe` ya no tiene servidor

`cliente/marketmax.py` se reescribió. Ahora:

- Busca `MarketMax.html` **al lado suyo**, después en `.\paquete\` y por último
  en `%LOCALAPPDATA%\MarketMax` (la caché del `.exe` viejo, para no mudarle el
  sitio donde ya tenía sus favoritos).
- Lo abre. Nada más. Sin socket, sin `http.server`, sin `127.0.0.1`.
- **Solo baja algo si no hay ningún `.html`** (primera vez o se borró). Ahí baja
  el paquete publicado y lo arma con la misma regla que `armar_paquete.py`
  (datos escapados `<`→`\u003c`, U+2028/9).
- Acepta `--arpdf RUTA` (lo que pasa Windows cuando el `.exe` es el programa
  predeterminado de los `.html`), `--no-abrir` y `--offline` por compatibilidad.

**OJO, riesgo que queda:** si alguien asocia el `.exe` a los `.html`, Windows
arranca el navegador con la carpeta de trabajo del `.exe`. Los hijos heredan esa
carpeta y **el arranque del día puede fallar al borrar/mover la carpeta**. El
programa hace `os.chdir()` antes de abrir para soltar la referencia, pero lo
correcto es **no asociarlo**; el `LEEME` no lo pide y no hay que pedirlo.

### 2. Verificación apuntada a lo que se manda

`armar_paquete.py --verificar` ya no levanta el `.exe` y le pide `/api/stats`
(eso probaba la versión que **no** es). Ahora:

- Lee el bloque `mm-datos` del `.html` y comprueba productos y los 5 supers.
- Corre `MarketMax.exe --no-abrir` y exige que **encuentre** el `.html`, que no
  baje nada, que termine solo y que **no mencione ningún puerto**.
- Abre `file:///…/MarketMax.html` con Playwright y usa Gestionar de verdad.

Resultado: **19/19**.

### 3. DOS bugs que estaban tapados y aparecieron al probar

**(a) `armar_html()` nunca sacaba el `<script src="modo-local.js">`.**
La etiqueta real que genera `index.html` está dentro de un `document.write`:

```js
document.write('<script src="modo-local.js"><\/script>');
```

El `re.sub` original solo buscaba la etiqueta partida en el HTML, así que no
coincidía nunca. En `file://` el navegador pedía un archivo que no está al lado;
si lo encontraba (una copia vieja), cargaba el adaptador **sin datos**. No se
notaba porque el adaptador embebido ya estaba cargado: el segundo pedido se
ignoraba. Ahora se reescribe `src=` → `data-src="mm-embebido"`.

**(b) Las pruebas viejas no arrancaban la página con la localidad puesta.**
El modal de bienvenida (`<dialog id="localidad-modal">`) se abre en
`DOMContentLoaded`; escribir `localStorage` **después** del `goto` no lo evita y
el modal intercepta el click de Gestionar (30 s de timeout). Se arregló con
`add_init_script` **antes** del `goto`.

### 4. La carpeta vieja bloqueada: no es un proceso

No era un `MarketMax.exe` vivo (0 procesos), ni un archivo abierto: los 4
archivos que tenía **se pudieron borrar**, y el `.zip` de al lado se borró sin
problema. Lo que no se puede es borrar la **carpeta** (error 32, "siendo
utilizado en otro proceso"), aunque esté vacía. Probado y descartado:

| Prueba | Resultado |
| --- | --- |
| `RemoveDirectory` (PowerShell, Python, `rd` de cmd, Win32 directo) | error 32 |
| `Directory.Move`, `MoveFileExW` a un nombre nuevo | error 32 |
| `NtQueryInformationFile(FileAccessInformation)` | `lectores=N, escritores=0` |
| Recorrido de todos los handles del sistema | no aparece nadie |
| Renombrar con `*`, `a*`, `M*`… (el asterisco obliga al camino por nombre) | error 32 |
| `CIM_Directory.Delete` | pide admin |
| `\\?\D:\…` (sintaxis de ruta larga) | error 32 |

Que se puedan borrar los hijos y no la carpeta, que esté vacía y que **ningún
proceso la tenga abierta** es el patrón de un handle de directorio **sin dueño
vivo** (típico de un indexador o antivirus). No se cierra por API: **se va con un
reinicio**.

Para que no vuelva a pasar, sin reiniciar:

- En su PC, lo que importa es **descomprimir**: la carpeta vieja **no hace
  falta borrarla**. Se descomprime la nueva al lado —el nombre del `.zip` lleva
  la fecha, así que el nuevo nunca pisa el viejo— y se borra la vieja cuando se
  pueda.
- En la de Juan, la copia de lo que tenía está guardada en
  `dist\respaldos\MarketMax-para-mama-vieja` (se pudo **copiar** aunque no
  borrar).

Y por el otro lado del problema, el "acceso denegado" que sale al **guardar** un
zip dentro de una carpeta que tiene ese mismo zip **abierto** en el Explorador
(imposible de diagnosticar con ese mensaje): el paquete ahora sale como
`Carpeta-MarketMax-<fecha>.zip`, así que el de hoy nunca pisa un archivo abierto.

### 5. El paquete de Actions seguía saliendo con `supers: []`

La causa **no** era `db/esquema.py`. Se probó con una base nueva en memoria: el
`INSERT OR IGNORE` siembra los 5 y `build_paquete.py` los encuentra.

La causa es de tiempo:

| Cuándo | Qué |
| --- | --- |
| 13/12 **02:56** | corrida #14 de "Actualizar precios", SHA `00d1141` |
| 13/12 **18:48** | commit `091fbd5` — el que agrega el seed a `esquema.py` |

`git show 00d1141:db/esquema.py` **no tiene** el `INSERT`. O sea: la corrida #14
publicó con el código viejo, y el arreglo de la sección 52 **todavía no corrió
nunca en Actions**. El Release del 13/12 (`supers: []`) lo va a pisar la corrida
del lunes 14 a las 08:17, que ya lleva el seed.

Para que esto **no pueda volver a pasar en verde**:

- `build_paquete.py` corta con error si falta alguno de los 5 (en vez de armar
  un paquete mudo) y, al publicar, escribe `logs/paquete_publicado.json`.
- `resumen_final.py` lee el `datos.json` **del zip** y falla si falta un súper,
  si no hay productos, o si no se publicó. Probado: detecta justo el caso que
  pasó en verde dos veces.

### 6. Lo que se publicó a mano

El paquete local se publicó sobre el Release `datos-2026-12-11` (el más nuevo
con datos completos). Eso **no** hace que el `.exe` lo use: el programa busca
el primer release con tag `datos-*`, que sigue siendo `datos-2026-12-13` (el
vacío). La consecuencia concreta:

> Si a mamá le llega la carpeta **sin** el `.html` antes del lunes, el `.exe`
> baja el `datos-2026-12-13` y arma una página **sin comparaciones**.

Con el `.html` presente —que es como viene la carpeta— no pasa nada.

**Otra cosa que se encontró midiendo:** la base de la PC tiene **una sola** fila
con fecha 2026-12-11, y es un precio centinela (`999999.0`) de un producto de
VEA que en COTO vale 2790. `MAX(date)` la toma como "datos del 11", cuando todo
lo demás es del 10. No se tocó (es cambio de datos, no de este arreglo), pero
queda anotado.

### Pendientes que deja esta sección

- Reiniciar la PC para poder borrar `D:\Escritorio\MarketMax-para-mama`.
- Correr la corrida del lunes y confirmar `supers` con los 5 en el Release
  del 14 (o dispararla a mano con el token).
- El precio centinela `999999.0` de VEA que corre la fecha de datos un día.
- Verificar la de-suspensión de la ventana de 07:50 (sigue sin observarse de
  punta a punta).

---
