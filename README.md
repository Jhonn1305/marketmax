# MARKETMAX

Comparador de precios de supermercados entre **VEA** y **COTO**.

## Arrancar (manual)

```powershell
.\arrancar.bat
```

Levanta el servidor en `http://localhost:3000` y el túnel público de Cloudflare.
La URL pública cambia en cada arranque y queda en `logs\url_publica.txt`.
El servidor también la expone en `GET /api/ping`, así `MarketMax.bat` la puede leer
por red sin adivinar.

## Actualizar precios

Automático: todos los días a las **08:00** corre `actualizar.bat`
(tarea programada "MarketMax - Actualizar"):

```
VEA.py → VEA_promotions.py → COTO.py --walk → load.py → export_history.py → push
```

Si la PC está apagada a esa hora, la tarea arranca sola al encenderla.
El log de cada corrida queda en `logs\actualizacion.log`.

Manual, cuando la PC ya está encendida:

```powershell
.\actualizar.bat
```

Solo recargar la base desde los JSONL ya descargados (sin scrapear):

```powershell
D:\Python\python.exe db\load.py
```

## Lo que va al repositorio

El repo es un **respaldo**, no la fuente de verdad. Guarda código y lo mínimo
irrecuperable:

| Se versiona | Por qué |
|---|---|
| Código (`app/`, `VEA/`, `COTO/`, `db/*.py`, `scripts/`, `tests/`, `utils/`) | Es lo que hay que recuperar si se rompe algo |
| `db/history/price_history.jsonl.gz` | ~430 KB. Los puntos que usa el gráfico "Ver más". No se puede reconstruir |
| `README.md`, `.bat` | Documentación y operación |

| NO se versiona | Por qué |
|---|---|
| `db/marketmax.db` (17 MB) | Cambia todos los días; llenaría el repo. La base se reconstruye con `load.py` |
| `VEA/*.jsonl`, `COTO/*.jsonl` | ~21 MB, se regeneran con los scrapers |
| `config.json`, `VEA/vea_session.json` | Contienen cookies de VEA |

**Regenerar el historial** (si se necesita):

```powershell
D:\Python\python.exe db\export_history.py
```

## Estructura

```
MARKETMAX/
├── app/                Servidor Node + frontend (server.js, public/)
├── db/
│   ├── load.py         Carga los JSONL a SQLite
│   ├── export_history.py  Exporta el historial de gráficos
│   ├── history/        price_history.jsonl.gz (versionado)
│   └── marketmax.db    Base de datos (NO versionada)
├── VEA/
│   ├── VEA.py          Scraper del catálogo
│   ├── VEA_promotions.py  Aplica descuentos vía /_v/search-promotions
│   └── vea_catalogo_v4.jsonl (NO versionado)
├── COTO/
│   ├── COTO.py         Scraper del catálogo
│   └── coto_catalogo_v1.jsonl (NO versionado)
├── scripts/            encender.py, estado_red.py, instalar_guardian.bat
├── utils/              Mantenimiento manual (ver utils/README.md)
├── tests/              Pruebas y diagnósticos (ver tests/README.md)
├── archive/            Código viejo y backups, no se usa
├── logs/               Logs, URL del túnel (no versionado)
├── arrancar.bat        Servidor + túnel (manual)
├── actualizar.bat      Scrapeo completo + push (tarea diaria 08:00)
├── abrir_puertos.bat   Abre 3000 y 8765 en el firewall (una vez, admin)
├── cliente/            Lo que se le entrega a otras personas
│   ├── MarketMax.bat   Pide encendido y abre la página
│   ├── preparar_acceso.bat  Genera para_<usuario>/ lista para copiar
│   └── revertir_ip.bat/.ps1 Deshace la IP fija (admin)
├── exe/                Versión .exe autocontenida (ver "Opción B")
│   ├── MarketMax.cs    Mismo flujo en C#
│   └── build_exe.bat   Compila con el config embebido
├── config.json         regionId, canal y cookie de VEA (NO versionado)
└── Dockerfile          Imagen para deploy (NO versionado)
```

## Cómo funciona el precio

El precio final se calcula en `VEA_promotions.py`:

```
price_final = price_base × (1 − effectiveDiscount)
```

- **`price_base`** viene del `catalog_system` de VEA (`Price` del seller 1). **Nunca se modifica.**
- **`effectiveDiscount`** viene de `POST /_v/search-promotions`.
- **`price_final`** es el resultado. Se recalcula siempre desde el base, así que el script es idempotente.

Si `load.py` encuentra un producto que ya no viene en el JSONL, lo reconsulta
contra VEA antes de flaggearlo: puede estar sin stock y seguir existiendo con
otro precio.

### Detalles de VEA que costó descubrir

- La cookie `vtex_segment` **cambia el precio**: sin ella, algunos productos
  vuelven `$1000`/sin stock; con ella, `$990`/con stock.
- `catalog_system` devuelve el producto aunque esté sin stock; la búsqueda
  (`hideUnavailableItems=true`) lo filtra.
- `ListPrice` viene con los decimales corridos: hay que dividir por 100.
- Los descuentos **no** están en `teasers` (siempre vacíos). Están sólo en
  `/_v/search-promotions`.
- `COTO.py` necesita el flag `--walk` para recorrer todas las categorías.

## Encendido remoto

## Acceso de otras personas

Hay **un solo `MarketMax.bat`** que lee un `config.txt` de su misma carpeta.
Eso permite dar acceso a cualquiera sin tocar código.

### Generar la carpeta para una persona

```powershell
.\preparar_acceso.bat <usuario>
```

Pide el nombre del usuario (debe existir en la web) y crea
`para_<usuario>\` con:

```
para_raderlycampos/
├── MarketMax.bat    (el mismo para todos)
├── config.txt       (IP, MAC y el código de acceso de ESA persona)
└── LEEME.txt
```

Se copia esa carpeta a la PC de la persona. Doble clic en `MarketMax.bat` y
listo: se abre la página **ya con su sesión**, sin escribir usuario ni clave.

### Por qué hace falta el código de acceso

La URL del túnel cambia todos los días, y el navegador guarda la sesión **por
dominio**. Sin el código, la persona tendría que escribir su clave en cada
arranque. El `.bat` abre la página con `?acceso=<código>`, la página lo canjea
en `/api/acceso` y guarda el token.

- El código se guarda **hasheado** (SHA-256) en la columna `users.access_hash`.
- No reemplaza a la contraseña: sirve sólo como atajo para esa PC.
- Se puede invalidar regenerándolo (`db/generar_acceso.py <usuario>`), y en
  ese momento todas las PCs con el código viejo dejan de entrar solas.

### Cuentas: cuántas y con qué límites

**No hay tope total de usuarios.** El límite es de *registro por hora*:

| Regla | Valor actual |
|---|---|
| Registros por IP | **5 por hora** (el 6º da 429) |
| Intentos de login por IP | 10 cada 15 minutos |
| API de productos por IP | 300 por minuto |
| Usuarios totales | **sin límite** (SQLite aguanta miles) |

> **Ojo con el límite de 5 por hora:** es por IP, y toda la casa sale al mundo
> con la misma IP pública. Si en algún momento se crean varias cuentas juntas,
> hay que esperar la hora. Para 3-4 personas no es problema.

Cambiar los límites: líneas 90-92 de `app/server.js`.

### Qué hace `MarketMax.bat`

1. Lee `config.txt`.
2. ¿El servidor responde? → obtiene la URL y **abre el navegador** con el código.
3. ¿El guardián responde? → PC suspendida, la despierta.
4. ¿La PC contesta al ping? → está encendida, pero el servidor no responde
   (avisa del firewall en vez de mandar un WoL inútil).
5. Nada contesta → manda Wake-on-LAN y espera.

Si falta el túnel, le pide al guardián que lo levante y espera la URL nueva.
En todos los casos la página se abre automáticamente.

### La página pide login al entrar

Si no hay sesión, la web abre el diálogo de usuario y contraseña. Así cada
persona ve **su propia watchlist** y no la de quien usó la PC antes.
Con un `config.txt` válido la sesión se restablece sola y el diálogo no aparece.

### Modo invitado

Cerrar el diálogo (con el botón "Cerrar", la tecla Esc o un clic afuera)
equivale a **entrar como invitado**:

| | Invitado | Con cuenta |
|---|---|---|
| Ver productos, precios, gráficos | Sí | Sí |
| Búsqueda y filtros | Sí | Sí |
| Ver historial ("Ver más") | Sí | Sí |
| Guardar en watchlist | No (pide cuenta) | Sí |
| Reportar un error | No (pide cuenta) | Sí |
| Agregar producto manual | No (pide cuenta) | Sí |
| Escribe algo en la base | **Nunca** | Sí |

La primera vez aparece un aviso amarillo: *"Estás como invitado. Podés ver y
comparar todo, pero nada se guarda"*, con un botón para ingresar. El diálogo
**no vuelve a aparecer solo** en esa PC; para revertirlo, el botón "Ingresar"
o `localStorage.removeItem('marketmax_invitado')` en la consola.

En el servidor, los tres endpoints que escriben exigen sesión:

```
POST /api/watchlist       -> 401 sin sesión
POST /api/report          -> 401 sin sesión  (guarda quién lo envió)
POST /api/manual_product  -> 401 sin sesión
```

Los reportes guardan `user_id` y `username`. Los anteriores a este cambio
quedaron sin dueño (`NULL`).

### Opción B: un solo `.exe` para todos

Para mandar **un solo archivo** en vez de una carpeta:

```powershell
exe\build_exe.bat
```

Genera `exe\MarketMax.exe` (**~11 KB**). Es el **mismo archivo para cualquier
persona**: sólo lleva la IP y la MAC de esta PC, **nunca usuarios ni claves**.

Doble clic y funciona igual que el `.bat`: aparece la ventana negra, cuenta el
progreso y abre la página. Cada persona escribe ahí su usuario y clave (o se
registra), y elige si quiere que la sesión se recuerde.

> Si ponés un icono en `exe\MarketMax.ico`, se usa automáticamente.

Requisitos para recompilar: sólo el `csc.exe` que viene con Windows. No hace
falta instalar Visual Studio ni el .NET SDK.

#### Por qué Defender no lo marca

Un ejecutable pequeño, sin firma, que hace llamadas de red es exactamente el
patrón que dispara heurísticas (`Trojan:Win32/Wacatac.B!ml`). Se diseñó el
código evitando cada factor de riesgo:

| Factor que dispara detecciones | Cómo se evitó |
|---|---|
| Código ofuscado / cifrado de strings | Todo el código es legible; el `config` va en claro |
| Ventanas ocultas o procesos sigilosos | La consola es **visible**: muestra todo el progreso |
| Autoinyección, packers, desempaquetado | `/target:exe` plano; sin recursos comprimidos |
| Persistencia, registro, tareas programadas | No toca el registro ni crea tareas |
| Descarga o ejecución de código remoto | No descarga ni ejecuta nada |
| Invocar `cmd`/`powershell` para esconderse | No lanza otros procesos (sólo abre el navegador) |
| Compresión UPX | Nunca se comprime |

Verificado con `MpCmdRun -Scan -ScanType 3`: **"found no threats"**.

Lo que queda fuera de control: los binarios sin firma arrancan con reputación
baja, y en alguna PC con firmas desactualizadas podría salir una advertencia
(se resuelve con "Más información → Ejecutar de todas formas", o enviándolo a
[envío de falsos positivos de Microsoft](https://www.microsoft.com/en-us/wdsi/filesubmission)).
Lo que de verdad lo resuelve es un certificado de firma de código (de pago),
que para dos personas no se justifica.

#### Mantenimiento

`exe/MarketMax.cs` es una **segunda implementación** del flujo del `.bat`.
Si cambiás la lógica de `MarketMax.bat`, replicála en el `.cs`.
`MarketMax.bat` sigue siendo el original y el que conviene probar primero.

### Recordar este dispositivo

El diálogo de login tiene una casilla **"Recordar este dispositivo"**:

| Casilla | El navegador guarda la sesión en | Dura el token en el servidor |
|---|---|---|
| Tildada | `localStorage` (sobrevive al cierre) | **30 días** |
| Sin tildar | `sessionStorage` (muere al cerrar pestaña) | 1 día |

Aunque el navegador conserve el token, un token vencido deja de valer y el
servidor lo borra. Configurable en `app/server.js`:

```js
const DIAS_SESION  = 1;   // sin recordar
const DIAS_RECORDAR = 30; // con "recordar este dispositivo"
```

### Requisito una sola vez: abrir puertos

Windows bloquea las conexiones de la red local por defecto. Sin esto, las
otras PCs no pueden conectarse aunque el servidor esté andando:

```powershell
.\abrir_puertos.bat      (pide permisos de administrador)
```

Abre el 3000 y el 8765 en **Dominio, Privada y Pública**. Desde internet sigue
todo cerrado: se usa el túnel de Cloudflare.

Los tres perfiles se abren a propósito. Windows puede reclasificar la red de
casa como *Pública* al cambiar de router o al reinstalar, y si la regla no
cubre ese perfil el `.exe` deja de encontrar la PC **sin ningún aviso**.
Verificalo con:

```powershell
netsh advfirewall firewall show rule name="MarketMax 3000"
```

Debe decir `Perfiles: Dominio,Privada,Pública`. Si dice solo `Dominio,Privada`,
volvé a correr `abrir_puertos.bat`.

Equivalente en PowerShell: `scripts\configurar_firewall.ps1`.

### Requisito una sola vez: IP fija en la PC

El `.exe` de `MarketMax` lleva grabada la IP `192.168.1.46`. Si el router le
asigna otra, el `.exe` deja de encontrar la PC y no hay forma de que lo sepa.

Por eso la IP está fijada **en Windows**, no pedida por DHCP:

```
Origen: Manual
DHCP:   Disabled
```

El router de Movistar (Askey RTF8225VW) **no permite reservar la IP**: sus
CGIs (`cbGetLanHostList.xml`, `cbGetDhcpv4ServerPool`, `cbDhcpV4SvrPoolGetStatic`)
se cuelgan y nunca responden. La tabla ARP del panel tampoco sirve sin sesión.
Por eso la reserva se hace del lado del cliente.

DNS de Movistar queda fijo a mano (`186.130.128.250`, `186.130.129.250`):
al desactivar DHCP se pierden si no se declaran explícitamente.

Para deshacerlo (conflicto de IP, cambio de router o de red):

```powershell
.\revertir_ip.bat        (pide permisos de administrador)
```

Vuelve a DHCP y muestra la IP resultante. Si el router devuelve `.46`, el
`.exe` sigue funcionando sin recompilar. Si devuelve otra, hay que recompilar.

## Qué revisar si deja de funcionar

Ordenado de lo más probable a lo menos. Parar en el primer paso que falla.

### 1. ¿La PC tiene la IP grabada en el `.exe`?

```powershell
Get-NetIPAddress -InterfaceAlias "Ethernet" -AddressFamily IPv4
```

Debe decir `192.168.1.46` con `PrefixOrigin = Manual`.

- **Otra IP, origen `Dhcp`** → el DHCP la pisó. Volver a fijarla (ver
  "IP fija en la PC") o correr `revertir_ip.bat` y recompilar el `.exe`.
- **Sin IP** → problema de cable o de router, no de MarketMax.

### 2. ¿El firewall deja entrar en el perfil actual?

```powershell
Get-NetConnectionProfile | Select-Object InterfaceAlias, NetworkCategory
netsh advfirewall firewall show rule name="MarketMax 3000"
```

La categoría de la red puede ser `Private` o `Public`, pero la regla debe
decir `Perfiles: Dominio,Privada,Pública`. Si no, correr `abrir_puertos.bat`.

Este es el fallo **más silencioso** de todos: si Windows pasa la red a
`Pública` y la regla no la cubre, el `.exe` dice "La PC no responde" aunque
esté encendida. Antes de sospechar de otra cosa, mirar acá.

### 3. ¿El guardián y el servidor están arriba?

En la PC anfitriona:

```powershell
Invoke-WebRequest http://127.0.0.1:8765/ping
Invoke-WebRequest http://127.0.0.1:3000/api/stats
```

- **8765 no responde** → el guardián no está corriendo. Reinstalarlo con
  `scripts\instalar_guardian.bat`, o revisar la tarea "MarketMax - Guardian".
- **8765 sí, 3000 no** → el guardián está pero Node se cayó. Abrir
  `/encender` en el navegador (`http://127.0.0.1:8765/encender`) lo levanta.

### 4. ¿La URL del túnel sigue viva?

El túnel de Cloudflare cambia de dirección **cada vez que arranca**. Una URL
guardada de ayer da `530` o `1033`.

```powershell
Invoke-WebRequest http://127.0.0.1:3000/api/ping
```

Si la URL que devuelve no abre, el túnel murió pero `url_publica.txt` quedó
viejo. `MarketMax.exe` y `MarketMax.bat` ya lo detectan y piden una nueva
(`/tunel`); abrir a mano la URL vieja no.

**El caso más engañoso: cloudflared zombi.** El proceso sigue vivo (`tasklist`
lo lista), `/quicktunnel` devuelve una URL vieja, y el `.exe` falla igual. En
ese estado el guardián viejo respondía "El túnel ya estaba corriendo" y no
hacía nada. Se arregló: ahora consulta `/ready`, y solo si responde **200**
considera que hay túnel. Si no, mata el proceso y levanta uno nuevo.

Para comprobarlo a mano:

```powershell
Invoke-WebRequest http://127.0.0.1:20241/ready -SkipHttpErrorCheck |
    Select-Object StatusCode
```

- `200` → conectado, la URL sirve.
- `503` → cloudflared está sordo. Matarlo (`taskkill /F /IM cloudflared.exe`)
  y pedir `/tunel` de nuevo.

Nunca confíes en que "el proceso exista": es exactamente lo que hace fallar
todo sin dar una pista clara.

### 5. ¿Se está abriendo desde la misma red?

El `.exe` lleva una IP privada (`192.168.1.46`). **Solo funciona dentro de la
red de casa.** Desde otra casa o con datos móviles no llega nunca.

Para otras casas usar la URL del túnel, no el `.exe`.

### 6. ¿Windows Defender bloqueó el `.exe`?

El `.exe` es nuevo y no está firmado. La primera vez que se ejecuta en una PC
ajena, SmartScreen puede frenarlo. Es un clic en **Más información → Ejecutar
de todas formas**; no vuelve a aparecer. Si Defender lo marca como amenaza,
es un falso positivo de heurística — verificar el hash
(`Get-FileHash exe\MarketMax.exe`) contra el del repositorio.

### Prueba rápida de punta a punta

Desde otra PC de la red, sin abrir el `.exe`:

```powershell
Test-NetConnection 192.168.1.46 -Port 3000
Test-NetConnection 192.168.1.46 -Port 8765
```

Ambos deben dar `TcpTestSucceeded : True`. Si fallan, el problema es de red
(pasos 1, 2 o 3), no del `.exe`. Si pasan y el `.exe` igual no abre, el
problema es del túnel (paso 4).


## Anuncios: por qué no dan plata hoy

La página es **pública sin login** para leer precios (`/api/products`,
`/api/categories`, `/api/history` no piden token; solo la watchlist lo pide).
Eso técnicamente permite mostrar anuncios. Pero monetizar no se sostiene:

- **El tráfico es de dos personas.** AdSense pide tráfico real y sostenido;
  con 2 visitas diarias el ingreso es literalmente cero.
- **La URL cambia todos los días.** Los anunciantes necesitan un dominio
  estable. Aprobar un sitio `*.trycloudflare.com` que cambia a diario no pasa
  la revisión.
- **La PC se apaga.** Los anuncios necesitan disponibilidad continua; un
  servidor dormido el 80% del día no califica.
- **Contenido de terceros.** Scrapeamos precios de VEA y COTO. Mostrar
  anuncios en una página con catálogos ajenos puede chocar con sus términos.

**Si algún día el objetivo es monetizar**, el camino sería otro, en este orden:
dominio propio (para el túnel con nombre y una URL fija) → hosting 24/7 →
tráfico real → recién ahí anuncios. No al revés.

Documentado como intención, no como plan.

### Endpoints del guardián (puerto 8765)

| Ruta | Qué hace |
|---|---|
| `GET /ping` | Estado: `{ok, servidor, host}` |
| `GET /encender` | Levanta el servidor Node si no corre |
| `GET /tunel` | Levanta `cloudflared` y devuelve la URL nueva |

### Lo que funciona y lo que no

| Estado de la PC | ¿Lo despierta `MarketMax.bat`? |
|---|---|
| Encendida | Sí — al toque |
| **Suspendida (S3)** | **Sí** — probado de punta a punta |
| Apagada, misma red de casa | No — el router no tiene Wake-on-LAN |
| Apagada, desde otra red | No |

Esta PC soporta **S3** (no S0), así que el Wake-on-LAN clásico es viable.
La placa (ASRock A320M-HDV R4.0) tiene Wake-on-LAN activado en la placa de red
Realtek, con "Descarga ARP" y "Reactivar en Magic Packet" encendidos.

**La PC está configurada para suspenderse a los 30 minutos** (`powercfg`).
Antes nunca lo hacía, así que el escenario remoto no se daba nunca.

### El límite es el router

El Askey RTF8225VW de Movistar **no tiene Wake-on-LAN**. Se revisaron las 41
páginas del firmware (`/monu.asp`) y no hay ninguna opción de WOL. Lo que sí
tiene:

- `dhcp.asp` con reservas estáticas (`reserved_ipv4_addr`)
- `natportmap.asp` con redirección de puertos (incluye UDP)

Para encender una PC **apagada desde fuera de casa** haría falta abrir UDP 9 al
internet y usar un servicio externo que mande el magic packet. Abre un puerto y
depende de un tercero, así que se descartó.

**Alternativas si algún día hace falta:** router propio con WOL remoto
(~$40-60) o un relé Shelly en el botón de encendido (~$15).

### Acceso al panel del router

El panel web falla por HTTPS (certificado viejo). Usar HTTP plano:

```
http://192.168.1.1:8000/avanzada.asp      usuario admin
http://192.168.1.1:8000/avanzado.asp      usuario admin
```

Ambos usuarios existen según el propio `login.asp` del firmware. La clave es la
de la etiqueta. El login se puede probar por consola:

```powershell
D:\Python\python.exe utils\probar_login_router.py admin <clave>
```

### Instalar el guardián

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configurar_guardian.ps1
```

Crea la tarea "MarketMax - Guardian", que arranca `encender.py` al iniciar
sesión y queda escuchando en el puerto 8765. No necesita administrador.

### Preparar el acceso de una persona

```powershell
.\preparar_acceso.bat
```

Pregunta nombre, usuario y clave, y genera `para_<Nombre>\` con `MarketMax.bat`,
`config.txt` y `LEEME.txt`. Antes hay que haber corrido `abrir_puertos.bat`
una vez, como administrador.

> **Si cambia la IP de esta PC** (el router la reasigna), hay que volver a
> correr `preparar_acceso.bat` y copiar la carpeta de nuevo. Para evitarlo,
> reservar la IP en el router (`192.168.1.46` para la MAC `70:85:c2:c7:d5:43`).
> El panel abre por HTTP: `http://192.168.1.1:8000`.

### Tareas programadas que quedan instaladas

| Tarea | Cuándo | Qué hace |
|---|---|---|
| `MarketMax - Actualizar` | Diario 08:00, despierta la PC | Scrapeo completo + push |
| `MarketMax - Guardian` | Al iniciar sesión | Escucha el puerto 8765 (modo `--para-siempre`) |

Se pueden ver con `schtasks /Query /TN "MarketMax - Actualizar" /FO LIST`.

**Ya no hay tarea cada 10 minutos.** Existía una `MarketMax - Asegurar
guardian` que se ejecutaba 96 veces al día, y cada vez abría un **terminal
PowerShell que parpadeaba un segundo**. Se eliminó: el modo `--para-siempre`
del guardián ya se auto-recupera, y `-WindowStyle Hidden` no oculta nada
cuando la tarea corre en la sesión del usuario.

> Si algún día hace falta revivirla sin parpadeo, la tarea tiene que correr
> como **SYSTEM** (requiere administrador), porque una tarea en la sesión del
> usuario siempre puede mostrar consola.

### Qué queda corriendo y qué no

| Momento | Procesos vivos |
|---|---|
| Normal (PC en reposo) | Guardián + supervisor (2 python). Nada más |
| Tu mamá abre su archivo | + `node server.js` + `cloudflared` |
| Durante la actualización | Scrapeando; al terminar **cierra todo** |
| Al terminar la actualización | Solo el guardián; node y cloudflared se matan |

El final de `actualizar.bat` mata el servidor y el túnel a propósito: si
quedaran vivos, la PC nunca volvería a suspenderse y el túnel quedaría con una
URL que ya no sirve al día siguiente. El guardián los levanta cuando hace falta.

Solo se mata el `node` que corre `server.js`, no cualquier Node de la máquina.


### Por qué hacen falta tres tareas y no una

Windows **mata los procesos sin ventana al suspender la PC** (código
`0xC000013A`). Eso rompía dos cosas a la vez:

1. **El guardián** moría a las pocas horas. Sin guardián nadie puede pedir el
   túnel, y el `.exe` de la familia decía "No pude levantar el túnel".
2. **La actualización diaria** moría a los 2-4 minutos, antes de terminar el
   scrape de VEA (~8-9 minutos). El historial de precios se quedó congelado
   del 19 al 23 de noviembre.

Los arreglos:

- **`sin_dormir.py`**: `actualizar.bat` crea `logs\actualizando.lock` y lanza
  este script, que pide a Windows no suspender mientras el archivo exista. Al
  terminar, el `.bat` lo borra. Vigila un **archivo y no un PID** porque
  averiguar el PID del `cmd` desde un `.bat` es frágil.
- **`--para-siempre`**: el guardián corre como hijo de sí mismo; si el hijo
  muere, el supervisor lo revive en 10 segundos.
- **Tarea de refuerzo**: cada 10 minutos comprueba si el puerto 8765 escucha.
  Si no, levanta el guardián. Cubre el caso de que muera también el supervisor.

**Cómo verificar que la actualización corre** (no mirar la tarea: mirar el
historial):

```powershell
python -c "
import gzip, json, collections
c = collections.Counter()
with gzip.open(r'db/history/price_history.jsonl.gz','rt',encoding='utf-8') as f:
    for l in f:
        c[json.loads(l)['d']] += 1
for d in sorted(c): print(d, c[d])
"
```

Debe aparecer la fecha de hoy. Si la última fecha es vieja, la actualización
está fallando. `logs\actualizacion.log` muestra dónde se quedó: cada corrida
abre con `INICIO` y debe cerrar con `FIN`. Si hay `INICIO` sin `FIN`, la PC se
suspendió o el proceso se cortó.

### Una fuente caída no puede vaciar la base

El 23/11/2026 COTO devolvió **86 productos** en vez de 38.000 y los
comparables se derrumbaron de 6.643 a **317**. La guardia `min_lines` descartó
el JSONL corto (bien), pero `load.py` igual escribía `coto_available=0` y
`coto_price=NULL` en todos los productos, y después los mandaba a cuarentena
por "sin stock en ambos súper".

**Una fuente ausente no es una fuente vacía.** Ahora `load.py` distingue los
dos casos:

| Situación | Qué hace |
|---|---|
| COTO trae < 1000 líneas | Conserva precio y stock anteriores (no los pisa) |
| COTO trae datos normales | Actualiza como siempre |
| Falta cualquier fuente | **No guarda el historial del día** (sería un punto falso) |
| Faltan ambos datos | No juzga "sin stock": ese juicio necesita las dos fuentes |

Esa última fila es la importante: si un día VEA falla, el gráfico "Ver más" no
muestra una caída que nunca existió.

### COTO ya no tiene una categoría raíz

El scrape pedía `catalogo-almacen/_/N-m17c6b` asumiendo que era el catálogo
completo. COTO reasignó ese id a **"Comidas Congeladas"**: devolvía 86
productos y el resto desaparecía.

Ahora se pide **sin categoría**, que sí pagina el catálogo entero:

```
https://www.cotodigital3.com.ar/sitios/cdigi/browse/catalogo-almacen?format=json&Nrpp=100&No=0
```

Verificado: 38.458 productos en 88 segundos. Si algún día vuelve a salir corto,
la guardia `MIN_LINES_COTO` lo frena y ahora la base no se daña.

### Recuperar la base si se daña

El JSONL de COTO **se sobrescribe en cada corrida**, así que un scrape malo
destruye también la copia buena. Si los contadores se derrumban:

1. **Parar antes de que corra la tarea diaria** (o desactivarla).
2. Sacar el JSONL bueno del backup más reciente:
   `D:\Backups\marketmax_YYYY-MM-DD_*.zip` → `COTO\coto_catalogo_v1.jsonl`.
3. Restaurar la base desde el mismo backup (`db\marketmax.db`).
4. Re-correr `COTO.py` y `load.py`.

Los **precios** sobreviven a un scrape corto (no se tocan); lo que se pierde
es el flag de stock. El historial de otros días nunca se toca: cada fecha es
un `INSERT` separado.




## Stack

- **Backend:** Node + Express + better-sqlite3
- **Scrapers:** Python (`urllib`, `curl_cffi`)
- **Base:** SQLite
- **Acceso público:** Cloudflare Tunnel + rate limiting en login/registro

## Login y watchlist

Cada usuario tiene su propia watchlist guardada en la base (tabla `watchlist`).
Auth con `scrypt` y token Bearer. Endpoints en `app/server.js`.
