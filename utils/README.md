# utils

Scripts de mantenimiento manual. No son parte del pipeline; se corren a mano
cuando hace falta arreglar algo puntual.

| Archivo | Cuándo usarlo |
|---|---|
| `refetch_providencia.py` | Re-scrapea productos puntuales de VEA y actualiza el JSONL. Cambiá `PIDS` adentro con los `productId` a refrescar. |
| `fix_spaghetti.py` | Agrega al JSONL un producto que existe en VEA pero nunca se scrapeó. Cambiá `FALTANTES`. |
| `probe_params.py` | Compara qué devuelve VEA con y sin cookie. Útil si vuelven a aparecer precios que no coinciden con la web. |
| `build_release.py` | Arma la carpeta `release/` para deployar en Koyeb o Render. |

## Uso

```powershell
D:\Python\python.exe utils\refetch_providencia.py
```

Todos escriben directo sobre `VEA/vea_catalogo_v4.jsonl` y/o `db/marketmax.db`.
Después de correrlos, hay que recargar la base:

```powershell
D:\Python\python.exe db\load.py
```
