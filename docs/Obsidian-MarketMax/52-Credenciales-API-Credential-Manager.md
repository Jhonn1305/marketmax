# 52 — Credenciales de API: Windows Credential Manager

## Estado actual

UPCitemdb sigue en **plan free/trial**: no se necesita ni guarda ninguna key.
Límites del trial: 100 requests/día combinados, 40 búsquedas/día, burst
limitado. La muestra de 30 ya se corrió; la de 300 se acumula en varios días o
se hace con un proveedor pago si alguna vez se decide.

## Opciones de almacenamiento

| Opción | Ventaja | Desventaja |
|---|---|---|
| Variable de entorno | no queda en disco; fácil para CI | se pierde al cerrar consola; un proceso ya abierto no la hereda; puede salir en logs/entorno |
| Archivo local gitignored | persiste; fácil de leer por scripts y tareas | texto plano; puede filtrarse en backup/sync/copia; riesgo de commit |
| Windows Credential Manager | cifrado por Windows; atado al usuario; persiste; no hay secreto en archivos del repo | setup Windows; hay que setearla una vez; no sirve en CI/Linux |

Para este proyecto, si se consigue una key, la opción persistente recomendada es
Windows Credential Manager. Nunca se guarda dentro de `MARKETMAX`.

## Implementación

`utils/credential_store.py` usa la API nativa `advapi32` (`CredReadW`,
`CredWriteW`, `CredDeleteW`) vía ctypes. No agrega dependencias.

Target de Windows: `MarketMax:<servicio>`; para UPCitemdb:
`MarketMax:upcitemdb`. Tipo: credencial genérica, persistencia local del equipo,
usuario `MarketMax`.

CLI:

```powershell
python -u utils\credential_store.py set upcitemdb
python -u utils\credential_store.py status upcitemdb
python -u utils\credential_store.py delete upcitemdb
```

`set` pide la key con `getpass` (no se muestra) y no la imprime. `status`
muestra configurada/no configurada y cantidad de caracteres. `delete` la borra.

`tests/probar_upcitemdb_muestra.py` resuelve la key en este orden:
1. `UPCITEMDB_KEY` (entorno);
2. `UPCITEMDB_KEY_FILE` (archivo externo);
3. Windows Credential Manager `MarketMax:upcitemdb`.

Si no hay key, usa `/prod/trial` como siempre. El reporte guarda
`key_source` (env/file/credential-manager/none), nunca el valor.

Pruebas:

- roundtrip Credential Manager con secreto dummy: write → read igual → delete →
  read None;
- resolución de key: env gana, archivo gana si no hay env, Credential Manager
  gana si no hay los anteriores, sin key → `none`;
- no se guardó ninguna key real; `status` queda no configurada.

## Seguridad

- La key no se loguea, ni se imprime, ni se escribe en el repo.
- Para CI no sirve Credential Manager: usar `UPCITEMDB_KEY` desde secretos.
- Si la key se filtra, borrarla en UPCitemdb y rotarla.
