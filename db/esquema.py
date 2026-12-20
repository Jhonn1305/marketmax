"""esquema.py — las tablas de MarketMax en UN SOLO lugar.

POR QUE EXISTE
`db/load.py` creaba solo 5 tablas (products, stores, store_prices,
price_history, manual_products). El resto -users, watchlist, notificaciones,
alertas_*, grupos- las creaba `app/server.js`, porque el servidor siempre corre
en una PC donde ya existe la base.

En GitHub Actions NO existe: `db/marketmax.db` esta en `.gitignore` y el runner
arranca de cero. La primera corrida completa (10/12) lo destapo: `load.py`
funcionaba, pero despues `build_paquete.py` y `avisos_diarios.py` morian los dos
con `no such table: users`. Como las etapas llevan `continue-on-error`, el job
salia **verde** igual: el mismo "OK con 0 filas" de la seccion 27.

Ahora `load.py` crea TODAS las tablas antes de cargar. Cuando la base ya existe
(la PC), `CREATE TABLE IF NOT EXISTS` no toca nada: es inocuo.

IMPORTANTE: esto tiene que seguir coincidiendo con las tablas que crea
`app/server.js`. Si se agrega una tabla nueva alla, se agrega aca tambien.
"""

# El nucleo: lo que escriben los scrapers y lo que lee la pagina.
NUCLEO = """
CREATE TABLE IF NOT EXISTS products (
    ean            TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    brand          TEXT,
    cats           TEXT,
    updated_at     TEXT NOT NULL,
    quarantine        INTEGER DEFAULT 0,
    quarantine_reason TEXT
);

CREATE TABLE IF NOT EXISTS stores (
    id        TEXT PRIMARY KEY,
    nombre    TEXT NOT NULL,
    color     TEXT,
    orden     INTEGER NOT NULL DEFAULT 0,
    activo    INTEGER NOT NULL DEFAULT 1
);

-- LOS 5 SUPERMERCADOS, SEMBRADOS ACA A PROPOSITO.
--
-- POR QUE: `stores` es la lista que arma las columnas de la comparacion, el
-- semaforo y los graficos. En la PC tenia los 5 porque se cargaron a mano; en
-- un runner de GitHub Actions la base se crea de cero en cada corrida, la
-- tabla quedaba VACIA, y el paquete salia con `supers: []`. En la PC de mama
-- eso se veia como "la pagina abre pero no hay comparaciones ni graficos".
--
-- `SUPERS_ACTIVOS` en `db/load.py` estaba definido y no se usaba en ningun
-- lado: esta es la unica parte que sabia de los 5 supers y no se ejecutaba.
--
-- `INSERT OR IGNORE`: si la fila ya existe (la PC) no la toca, asi que no pisa
-- los colores ni el orden que haya cargados.
INSERT OR IGNORE INTO stores (id, nombre, color, orden, activo) VALUES
    ('vea',       'VEA',       '#6fbf73', 10, 1),
    ('coto',      'COTO',      '#d95d52', 20, 1),
    ('jumbo',     'Jumbo',     '#0d5c2b', 30, 1),
    ('carrefour', 'Carrefour', '#0057a0', 40, 1),
    ('atomo',     'Átomo',     '#f5a000', 50, 1);

CREATE TABLE IF NOT EXISTS store_prices (
    ean            TEXT NOT NULL,
    store_id       TEXT NOT NULL,
    price          REAL,
    unit_price     REAL,
    link           TEXT,
    available      INTEGER DEFAULT 0,
    discount       TEXT,
    updated_at     TEXT,
    sku            TEXT,
    PRIMARY KEY (ean, store_id)
);

CREATE TABLE IF NOT EXISTS price_history (
    ean         TEXT NOT NULL,
    date        TEXT NOT NULL,
    store_id    TEXT NOT NULL,
    price       REAL,
    unit_price  REAL,
    available   INTEGER,
    base        REAL,
    list        REAL,
    PRIMARY KEY (ean, date, store_id)
);

CREATE INDEX IF NOT EXISTS idx_sp_ean   ON store_prices(ean);
CREATE INDEX IF NOT EXISTS idx_sp_store ON store_prices(store_id);
CREATE INDEX IF NOT EXISTS idx_ph_ean   ON price_history(ean);
CREATE INDEX IF NOT EXISTS idx_ph_date  ON price_history(date);
CREATE INDEX IF NOT EXISTS idx_products_updated ON products(updated_at);

-- El EXISTS de "tiene stock" del listado recorre producto por producto.
-- Indice parcial (solo las filas comprables) sobre (store_id, ean).
CREATE INDEX IF NOT EXISTS idx_sp_disponible
    ON store_prices(store_id, ean) WHERE available = 1 AND price IS NOT NULL;
"""

# Las tablas de datos de usuarios. Las usan el servidor, los avisos y el
# paquete: si una sola falta, esas etapas se caen en un runner limpio.
USUARIOS = """
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ean TEXT, name TEXT, reason TEXT, details TEXT, created_at TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT UNIQUE NOT NULL,
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL
    -- access_hash y grupo_id se agregan en COLUMNAS_NUEVAS (abajo): la tabla
    -- ya existe en la PC desde antes y CREATE TABLE no toca las existentes.
);

CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS watchlist (
    user_id    INTEGER NOT NULL,
    ean        TEXT NOT NULL,
    list_name  TEXT NOT NULL DEFAULT 'General',
    note       TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, list_name, ean)
);
CREATE INDEX IF NOT EXISTS idx_watchlist_user ON watchlist(user_id);

CREATE TABLE IF NOT EXISTS notificaciones (
    user_id      INTEGER NOT NULL,
    ean          TEXT NOT NULL,
    activo       INTEGER NOT NULL DEFAULT 1,
    umbral_pct   REAL NOT NULL DEFAULT 5,
    dias_freno   INTEGER NOT NULL DEFAULT 7,
    ultimo_aviso TEXT,
    creado_en    TEXT NOT NULL,
    PRIMARY KEY (user_id, ean)
);

CREATE TABLE IF NOT EXISTS alertas_pendientes (
    user_id      INTEGER NOT NULL,
    ean          TEXT NOT NULL,
    motivo       TEXT NOT NULL,
    store_id     TEXT NOT NULL,
    precio       REAL,
    precio_antes REAL,
    pct          REAL,
    etiqueta     TEXT,
    updated_at   TEXT NOT NULL,
    PRIMARY KEY (user_id, ean, store_id)
);

CREATE TABLE IF NOT EXISTS alertas_enviadas (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    ean      TEXT NOT NULL,
    store_id TEXT NOT NULL,
    precio   REAL,
    agua_en  TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_alertas_enviadas_unico
    ON alertas_enviadas(user_id, ean, store_id, agua_en);

CREATE TABLE IF NOT EXISTS grupos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre    TEXT NOT NULL,
    creado_en TEXT NOT NULL
);

-- Chats de Telegram que reciben avisos (seccion 70). `user_id` NULL = chat
-- general (recibe los avisos de todos). `tipo` lo informa Telegram: group,
-- supergroup o private. Se carga con utils/bot_chat_id.py --asignar.
CREATE TABLE IF NOT EXISTS telegram_chats (
    chat_id    TEXT PRIMARY KEY,
    user_id    INTEGER,
    tipo       TEXT,
    titulo     TEXT,
    creado_en  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS grupo_invitaciones (
    codigo_hash TEXT PRIMARY KEY,
    grupo_id    INTEGER NOT NULL,
    creado_por  INTEGER NOT NULL,
    creado_en   TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    usado_por   INTEGER,
    usado_en    TEXT
);
CREATE INDEX IF NOT EXISTS idx_grupo_inv_grupo ON grupo_invitaciones(grupo_id);

CREATE TABLE IF NOT EXISTS sepa_checks (
    ean            TEXT NOT NULL,
    store_id       TEXT NOT NULL,
    fecha          TEXT NOT NULL,
    estado         TEXT NOT NULL,
    precio_sepa    REAL,
    precio_nuestro REAL,
    sepa_desc      TEXT,
    racha          INTEGER DEFAULT 0,
    PRIMARY KEY (ean, store_id)
);
CREATE INDEX IF NOT EXISTS idx_sepa_estado ON sepa_checks(estado);

-- EAN ya revisado a mano (sección 60).
--
-- POR QUÉ: load.py marca "Sin confirmar (nombres distintos entre supers)"
-- cuando dos cadenas nombran distinto el mismo código y no comparten 2 palabras
-- o una palabra + medida. Eso puede ser un EAN cruzado de verdad (dos productos
-- distintos con el mismo código) o simplemente que cada súper lo nombra a su
-- manera. El validador semanal resuelve algunos con SEPA, pero los que quedan
-- se vuelven a marcar TODOS los días: se revisan una y otra vez.
--
-- Acá queda el veredicto de la persona: `veredicto='igual'` -> es el mismo
-- producto (NO se marca), `'distinto'` -> es otro producto (SE MARCA como
-- "EAN cruzado confirmado", no como duda). load.py lo consulta y no vuelve a
-- preguntar. Si un día se equivocó, se borra la fila y se re-evalúa.
CREATE TABLE IF NOT EXISTS ean_revisados (
    ean        TEXT NOT NULL,
    veredicto  TEXT NOT NULL,           -- 'igual' | 'distinto'
    nota       TEXT,
    revisado   TEXT NOT NULL,
    PRIMARY KEY (ean)
);

-- Último precio con el que se REVISÓ un producto escondido (sección 60).
--
-- Si un producto está en cuarentena y ya lo miraste (✓ o ✗), no tiene sentido
-- volver a mostrarlo todos los días: es la misma decisión. Se guarda el precio
-- de ese día y se vuelve a mostrar SOLO si cambió.
--
-- `precio` es el más barato con stock que tenía cuando se revisó. Si hay ese
-- mismo precio, no se muestra; si cambió, sí (algo pasó con ese producto).
CREATE TABLE IF NOT EXISTS revisado_precio (
    ean      TEXT NOT NULL,
    precio   REAL,                      -- NULL = sin precio cuando se revisó
    revisado TEXT NOT NULL,
    PRIMARY KEY (ean)
);

CREATE TABLE IF NOT EXISTS cart_purchases (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    ean        TEXT,
    store_id   TEXT,
    price      REAL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cart_items (
    user_id  INTEGER NOT NULL,
    ean      TEXT NOT NULL,
    cantidad REAL DEFAULT 1,
    store_id TEXT,
    PRIMARY KEY (user_id, ean)
);
"""

# Productos manuales (paso 7): el precio vive en las tablas del nucleo; esta
# tabla dice QUIEN lo cargo y le avisa a load.py que no lo borre.
#
# `producto_ean` (paso 8): si el precio es de un producto del CATALOGO (lo
# eligio del buscador) ahi va el EAN de ese producto, y `ean` pasa a ser la
# clave con la que se guarda en store_prices. Si es NULL, es un producto
# inventado y `ean` es su codigo propio.
MANUALES = """
CREATE TABLE IF NOT EXISTS manual_products (
    ean          TEXT NOT NULL,
    store_id     TEXT NOT NULL,
    owner_id     INTEGER NOT NULL,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    producto_ean TEXT,
    PRIMARY KEY (ean, store_id, owner_id)
);
CREATE INDEX IF NOT EXISTS idx_manual_ean   ON manual_products(ean);
CREATE INDEX IF NOT EXISTS idx_manual_owner ON manual_products(owner_id);

-- LOCALES PROPIOS (paso 8). Un local que cargo el usuario y que NO es uno de
-- los 5 supermercados: una dietetica, la feria, un chino.
--
-- GUARDADO EN DOS TABLAS, a proposito:
--   * `locations` dice que existe, de quien es, su color y si se ve en las
--     comparaciones (es por usuario: cada uno ve el suyo).
--   * `stores` es la lista GLOBAL de supermercados, la que usa el listado y la
--     comparacion para armar las columnas. El local se registra ahi con un id
--     propio ya prefijado para que aparezca como una columna mas, sin tocar el
--     codigo que ya recorre `stores`.
-- La fila de `stores` NO se borra al borrar el local: `locations` manda.
CREATE TABLE IF NOT EXISTS locations (
    id         TEXT PRIMARY KEY,
    owner_id   INTEGER NOT NULL,
    nombre     TEXT NOT NULL,
    color      TEXT,
    en_compra  INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_locations_owner ON locations(owner_id);

-- Los 3 switches de "Gestionar > Configurar". Por usuario: cada uno decide
-- que ve. Ocultar NO borra nada, solo esconde.
CREATE TABLE IF NOT EXISTS manual_config (
    owner_id        INTEGER PRIMARY KEY,
    en_rankings     INTEGER NOT NULL DEFAULT 1,
    en_comparaciones INTEGER NOT NULL DEFAULT 1,
    ocultos         INTEGER NOT NULL DEFAULT 0,
    updated_at      TEXT NOT NULL
);
"""

# Columnas que se agregaron despues de que la tabla ya existia en la PC.
# `CREATE TABLE IF NOT EXISTS` NO las agrega: hay que hacerlo a mano.
# (tabla, columna, definicion)
COLUMNAS_NUEVAS = [
    ("manual_products", "producto_ean", "TEXT"),
    # `users.access_hash` (seccion 71): la agrego `app/server.js` en la PC,
    # pero en Actions la base nace de cero con este esquema y hay que crearla
    # aca. Sin ella `build_paquete.py` moria con "no such column" -> el paso
    # quedaba verde (continue-on-error), NO habia zip y el resumen final
    # decia "falta paquete de datos" (corridas del 15 y 16/12).
    ("users", "access_hash", "TEXT"),
    # `users.grupo_id`: la usa `build_paquete.py` para el perfil ("grupo") y
    # la crea `app/server.js` en la PC. En Actions faltaba tambien.
    ("users", "grupo_id", "INTEGER"),
]

TODO = NUCLEO + USUARIOS + MANUALES


def crear(con):
    """Crea todas las tablas que falten. No toca las que ya existen."""
    con.executescript(TODO)
    # Las columnas nuevas se agregan aparte: en una base que ya existe,
    # CREATE TABLE IF NOT EXISTS no toca la tabla y la columna no apareceria.
    for tabla, columna, definicion in COLUMNAS_NUEVAS:
        try:
            actuales = {d[1] for d in con.execute(f"PRAGMA table_info({tabla})")}
        except Exception:  # noqa: BLE001
            continue
        if actuales and columna not in actuales:
            con.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")
    con.commit()
    return con
