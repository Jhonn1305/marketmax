# MARKETMAX

Comparador de precios de supermercados entre **VEA** y **COTO**.

## Arrancar

```powershell
.\arrancar.bat
```

Levanta el servidor en `http://localhost:3000` y el túnel público de Cloudflare.
La URL pública cambia en cada arranque y queda en `logs\url_publica.txt`.

## Actualizar precios

```powershell
.\update_and_restart.bat
```

Corre `db/load.py` sobre los JSONL existentes y después arranca server + túnel.
Para precios nuevos de verdad hay que correr antes los scrapers:

```powershell
D:\Python\python.exe VEA\VEA.py              # catálogo (9 min)
D:\Python\python.exe VEA_promotions.py       # descuentos
D:\Python\python.exe COTO\COTO.py            # COTO
D:\Python\python.exe db\load.py              # recarga la base
```

## Estructura

```
MARKETMAX/
├── app/                Servidor Node + frontend
│   ├── server.js       API (Express + better-sqlite3)
│   └── public/         index.html
├── db/
│   ├── load.py         Carga los JSONL a SQLite
│   └── marketmax.db    Base de datos
├── VEA/
│   ├── VEA.py          Scraper del catálogo
│   └── vea_catalogo_v4.jsonl
├── COTO/
│   ├── COTO.py         Scraper del catálogo
│   └── coto_catalogo_v1.jsonl
├── VEA_promotions.py   Aplica descuentos vía /_v/search-promotions
├── scripts/            Utilidades de operación (sesión, config)
├── utils/              Mantenimiento manual (ver utils/README.md)
├── tests/              Pruebas y diagnósticos (ver tests/README.md)
├── archive/            Código viejo, no se usa (ver archive/README.md)
├── logs/               Logs y URL del túnel (no versionado)
├── arrancar.bat        Servidor + túnel
├── update_and_restart.bat
├── config.json         regionId, canal y cookie de VEA
└── Dockerfile          Imagen para deploy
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

## Stack

- **Backend:** Node + Express + better-sqlite3
- **Scrapers:** Python (`urllib`, `curl_cffi`)
- **Base:** SQLite
- **Acceso público:** Cloudflare Tunnel + rate limiting en login/registro

## Login y watchlist

Cada usuario tiene su propia watchlist guardada en la base (tabla `watchlist`).
Auth con `scrypt` y token Bearer. Endpoints en `app/server.js`.
