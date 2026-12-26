# Runtime del catálogo SQLite

Antes de preparar/compilar Electron:

```
npm ci --prefix catalog
```

`catalog/package.json` fija express y better-sqlite3 13 (prebuild Node-API compatible
con Electron). `preparar_electron.py` copia `catalog/node_modules` y
`app/server.js` a los recursos de la app, junto con una DB semilla.

