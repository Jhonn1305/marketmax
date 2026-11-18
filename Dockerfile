# MARKETMAX — imagen para Koyeb
FROM node:22-bookworm-slim

# python3: no hace falta para el server (solo para recargar la base a mano).
# make/g++: better-sqlite3 compila su binding nativo.
# tzdata + curl: fechas de Argentina y healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 make g++ tzdata curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV TZ=America/Argentina/Buenos_Aires
ENV NODE_ENV=production
ENV PORT=8000
# La base vive fuera del árbol de la app para sobrevivir a un volumen montado en /data.
ENV MARKETMAX_DB=/app/db/marketmax.db

WORKDIR /app

# Dependencias: better-sqlite3 se compila dentro de la imagen.
COPY app/package.json app/package-lock.json* ./
RUN npm install --omit=dev --no-audit --no-fund && npm cache clean --force

# Código
COPY app/server.js ./
COPY app/public ./public

# Base de datos ya cargada (+ config para los scrapers)
COPY db ./db
COPY VEA ./VEA

RUN mkdir -p /app/logs

EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s --start-period=25s \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/stats" > /dev/null || exit 1

CMD ["node", "server.js"]
