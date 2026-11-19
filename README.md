# MARKETMAX

Comparador de precios de supermercados entre **VEA** y **COTO**.

## Arrancar (manual)

```powershell
.\arrancar.bat
```

Levanta el servidor en `http://localhost:3000` y el túnel público de Cloudflare.
La URL pública cambia en cada arranque y queda en `logs\url_publica.txt`.
El servidor también la expone en `GET /api/ping`, así `MiMama.bat` la puede leer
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
│   └── vea_catalogo_v4.jsonl (NO versionado)
├── COTO/
│   ├── COTO.py         Scraper del catálogo
│   └── coto_catalogo_v1.jsonl (NO versionado)
├── VEA_promotions.py   Aplica descuentos vía /_v/search-promotions
├── scripts/            encender.py, estado_red.py, instalar_guardian.bat
├── utils/              Mantenimiento manual (ver utils/README.md)
├── tests/              Pruebas y diagnósticos (ver tests/README.md)
├── archive/            Código viejo, no se usa
├── logs/               Logs, URL del túnel (no versionado)
├── arrancar.bat        Servidor + túnel (manual)
├── actualizar.bat      Scrapeo completo + push (tarea diaria 08:00)
├── MiMama.bat          Pide encendido y muestra la URL del día
├── preparar_mama.bat   Genera la carpeta para la PC de mamá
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

`MiMama.bat` corre en la PC de mamá y hace tres intentos, en orden:

1. **¿El servidor responde?** → muestra la URL y abre el navegador.
2. **¿El guardián responde?** (PC suspendida) → le pide que despierte y levante el servidor.
3. **¿Nadie responde?** (PC apagada) → manda un paquete Wake-on-LAN.

Si el servidor está arriba pero el túnel no, llama a `/tunel` y el guardián
levanta `cloudflared` solo, espera la URL nueva y se la devuelve.

### Endpoints del guardián (puerto 8765)

| Ruta | Qué hace |
|---|---|
| `GET /ping` | Estado: `{ok, servidor, host}` |
| `GET /encender` | Levanta el servidor Node si no corre |
| `GET /tunel` | Levanta `cloudflared` y devuelve la URL nueva |

### Lo que funciona y lo que no

| Estado de la PC | ¿Lo despierta `MiMama.bat`? |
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

### Preparar la PC de mamá

```powershell
.\preparar_mama.bat
```

Hace todo de una vez: programa la tarea diaria, instala el guardián y genera
la carpeta `para_mama\` con `MiMama.bat` y `LEEME.txt` ya configurados con la
IP y MAC de esta PC. Se copia esa carpeta a la otra PC.

> **Si cambia la IP de esta PC** (el router la reasigna), hay que volver a
> correr `preparar_mama.bat` y copiar la carpeta de nuevo. Para evitarlo,
> reservar la IP en el router (`192.168.1.46` para la MAC `70:85:c2:c7:d5:43`).

### Tareas programadas que quedan instaladas

| Tarea | Cuándo | Qué hace |
|---|---|---|
| `MarketMax - Actualizar` | Diario 08:00, despierta la PC | Scrapeo completo + push |
| `MarketMax - Guardian` | Al iniciar sesión | Escucha el puerto 8765 |

Se pueden ver con `schtasks /Query /TN "MarketMax - Actualizar" /FO LIST`.

## Stack

- **Backend:** Node + Express + better-sqlite3
- **Scrapers:** Python (`urllib`, `curl_cffi`)
- **Base:** SQLite
- **Acceso público:** Cloudflare Tunnel + rate limiting en login/registro

## Login y watchlist

Cada usuario tiene su propia watchlist guardada en la base (tabla `watchlist`).
Auth con `scrypt` y token Bearer. Endpoints en `app/server.js`.
