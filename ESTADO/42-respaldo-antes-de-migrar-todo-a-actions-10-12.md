## 42. Respaldo antes de migrar todo a Actions (10/12)

### Por qué

Migrar la actualización diaria de la PC a GitHub Actions cambia **dónde corre**
todo. Antes de eso hace falta una foto de lo que hoy no se puede regenerar:
usuarios, favoritos, alertas, el historial de precios y los archivos con datos
de cada persona.

### `utils\respaldar.py`

```
python utils\respaldar.py                    # a respaldos\AAAA-MM-DD_HHMM
python utils\respaldar.py --comprimir         # ademas un .zip
python utils\respaldar.py --verificar RUTA    # comprueba un respaldo
```

**El punto delicado es la base.** SQLite deja los cambios recientes en
`marketmax.db-wal`, un archivo aparte que hoy pesaba **299 MB** (más que la
propia base, 228 MB). Copiar solo el `.db` con el servidor arriba guarda una
versión vieja o una corrupta. Por eso se usa **`VACUUM INTO`**, que es lo que
recomienda SQLite para un respaldo en vivo: escribe una base nueva y consistente
sin bloquear al servidor. Además hace `wal_checkpoint(TRUNCATE)` antes.

Qué guarda y qué no:

| Sí | No (se regenera) |
|---|---|
| `marketmax.db` consolidada | `logs/` |
| `config.json`, `config.txt` | `dist/` |
| `jumbo_session.json`, `vea_session.json` | `build/`, `__pycache__`, `node_modules` |
| `sucursales.json`, los 5 JSONL | Los `.db` viejos de `db/` |
| `db/history/`, `cliente/`, `exe/`, `scripts/`, `utils/`, `app/` | `tests/` |

Cada respaldo lleva un **`MANIFIESTO.json`** con el `sha256` de cada archivo, así
se puede verificar sin abrirlo. `--verificar` lo recorre y dice cuál falta o
cuál cambió.

### El respaldo hecho

```
respaldos\2026-12-10_0546\     66 archivos · 270 MB
  marketmax.db                 215 MB  (WAL consolidado)
  products=103.311 · store_prices=146.189 · price_history=664.605
  users=3 · watchlist=13 · manual_products=0
```

**Verificado: `66 ok, 0 distintos, 0 faltantes`.**

### Tres bugs del propio verificador

El `--verificar` marcó `CON PROBLEMAS` tres veces seguidas, y **las tres veces
el respaldo estaba bien**. Los bugs eran del verificador:

1. **El manifiesto guardaba `db\history\...` (separador de Windows).** En
   Python, `"db\\history"` es una **barra invertida literal**, así que armaba
   `db//history//...` y no encontraba nada. Se pasó a `.as_posix()`.
2. **La clave no era la ruta real del archivo.** `copiar_arbol` iba armando el
   camino desde el nombre de la carpeta, así que anotaba `db/history/x.gz`
   cuando el archivo estaba en `db_history/x.gz`. Ahora la clave sale de
   `item.relative_to(BASE)`.
3. **El verificador probaba una sola forma de aplanado.** Se le agregaron todas
   las variantes (`db_history/x.gz`, `db/history_x.gz`, `db_history_x.gz`), así
   puede leer respaldos hechos con las versiones anteriores.

Queda anotado porque es el mismo error de siempre: **la herramienta de control
falla más seguido que lo controlado**, y así se pierden horas buscando el
problema en el lugar equivocado (ver sección 27, "OK con 0 filas").

### Lo que este respaldo NO protege

- **No está fuera de la PC.** Vive en `D:\Escritorio\MARKETMAX\respaldos\`. Si se
  rompe el disco, se pierde igual. Hay que copiarlo a un pendrive o a Drive.
- **No incluye las fotos ni los archivos de `para_raderlycampos/`** (credenciales
  de la PC de mama), que están fuera del alcance del script.
- `respaldos/` está en `.gitignore`: contiene los teléfonos y las sesiones de los
  súpers, y el repo es **público**.

### Trampa de las pruebas que se cortan

Dos veces una prueba del navegador se cortó **antes de su limpieza** y dejó un
usuario `prueba_*` en la base. En la primera (paso 6) ese usuario **salió en el
paquete de la PC de mama**.

`utils\limpiar_usuarios_prueba.py` ahora además:

- Borra los **productos manuales** del usuario (antes quedaban con un
  `owner_id` que ya no existía).
- Tiene un **barrido final** de manuales huérfanos, que corre **aunque no haya
  usuarios de prueba** (antes salía antes con "No hay nada que limpiar" y dejaba
  justamente los huérfanos).

---
