/*
 * MarketMax - Worker de alertas (seccion 71).
 *
 * QUE HACE
 *   Recibe las alertas de la campanita que manda el paquete de mama (o
 *   cualquier PC que use el paquete) y las guarda en el repo, en
 *   `alertas_usuarios.json`. La corrida diaria de GitHub Actions lee ese
 *   archivo y lo pasa a la base, y despues `enviar_telegram.py` manda cada
 *   aviso al chat del usuario que corresponde.
 *
 *   El Worker NO habla con Telegram ni con la base. Solo:
 *     1. valida el codigo de acceso (el mismo `access_hash` de la web, que
 *        es sha256 del secreto; el Worker NUNCA guarda el secreto ni el hash
 *        del usuario: el repo tiene el hash y lo lee de GitHub en cada pedido);
 *     2. lee el archivo actual del repo, reemplaza las alertas de ESE usuario
 *        y lo vuelve a commitear.
 *
 * POR QUE LA VALIDACION ES ASI
 *   `db/generar_acceso.py <usuario>` crea `<usuario>-<secreto>` y guarda
 *   sha256(secreto) en `users.access_hash`. El paquete manda ese codigo y el
 *   Worker lo compara con `acceso` de `usuarios_alertas.json` (que se arma
 *   con `utils/exportar_usuarios_alertas.py`). Si el codigo no coincide con
 *   ningun usuario, no se guarda nada: el repo es publico y el archivo
 *   tambien, asi que un hash trae poco riesgo pero no queremos abrir la
 *   puerta a cualquiera.
 *
 * CONFIGURACION (en el Worker, Settings -> Variables and Secrets):
 *   GITHUB_TOKEN   secreto, token de GitHub con permiso de Contents: Read and
 *                  write SOLO sobre el repo. SIN esto el Worker no arranca.
 *   REPO           variable: "Jhonn1305/marketmax" (default si falta).
 *   ARCHIVO        variable: "alertas_usuarios.json" (default).
 *
 * ENDPOINTS
 *   POST /alertas   cuerpo: { "usuario": "raderlycampos", "codigo": "<usuario>-<secreto>", "alertas": ["779...", ...] }
 *   GET  /alertas?usuario=<usuario>  -> lo que hay guardado (para depurar)
 *   GET  /salud     -> { ok: true }
 *
 * COMO SE CREA: ver worker/alertas/DESPLIEGUE.md (paso a paso, sin instalar nada).
 *
 * PRIVACIDAD: el archivo queda en un repo PUBLICO. Solo tiene EANs (codigos
 * de barra) por usuario. Los EANs no dicen nada por si solos y es lo mismo
 * que ya viaja en el paquete de datos. Los codigos de acceso NO se guardan:
 * solo el hash sha256, que es publico por diseno.
 */
"use strict";

const REPO_DEFAULT = "Jhonn1305/marketmax";
const ARCHIVO_DEFAULT = "alertas_usuarios.json";
// Mas de esto no tiene sentido: una campanita con 5000 productos no es real y
// es la unica forma de que alguien llene el archivo a lo bobo.
const MAX_ALERTAS = 2000;

// ---------- respuestas ----------
function json(cuerpo, status = 200) {
  return new Response(JSON.stringify(cuerpo), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      // El paquete se abre como `file://` y su Origin es la cadena "null".
      // Sin esto el navegador bloquea la respuesta del Worker.
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Headers": "Content-Type",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    },
  });
}

function opciones() {
  return new Response(null, {
    status: 204,
    headers: {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Headers": "Content-Type",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Max-Age": "86400",
    },
  });
}

// ---------- sha256 ----------
async function sha256Hex(texto) {
  const bytes = new TextEncoder().encode(texto);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// Comparacion en tiempo constante (los dos son hex de 64, mismo largo).
function igualSeguro(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

// El codigo es "<usuario>-<secreto>", igual que en /api/acceso del servidor.
function partirCodigo(codigo) {
  if (typeof codigo !== "string") return null;
  // Por el PRIMER guion: el secreto (`token_urlsafe`) puede tener "-".
  // Con `lastIndexOf` el codigo de raderlycampos daba usuario
  // "raderlycampos-MWgV1iI5P5" -> "Usuario desconocido" (medido el 16/12).
  const i = codigo.indexOf("-");
  if (i <= 0) return null;
  return { usuario: codigo.slice(0, i).toLowerCase(), secreto: codigo.slice(i + 1) };
}

// ---------- GitHub ----------
function cabecerasGithub(token) {
  return {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${token}`,
    "User-Agent": "MarketMax-worker",
  };
}

// Lee un archivo del repo. Devuelve { texto, sha } o { texto: null, sha: null }
// si no existe (404).
async function leerArchivo(env, repo, archivo) {
  const url = `https://api.github.com/repos/${repo}/contents/${archivo}`;
  const r = await fetch(url, { headers: cabecerasGithub(env.GITHUB_TOKEN) });
  if (r.status === 404) return { texto: null, sha: null };
  if (!r.ok) throw new Error(`GitHub GET ${r.status}`);
  const d = await r.json();
  // GitHub devuelve base64 con saltos de linea.
  const bin = atob(d.content.replace(/\n/g, ""));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return { texto: new TextDecoder().decode(bytes), sha: d.sha };
}

async function escribirArchivo(env, repo, archivo, texto, sha, mensaje) {
  const url = `https://api.github.com/repos/${repo}/contents/${archivo}`;
  const b64 = btoa(unescape(encodeURIComponent(texto)));
  const cuerpo = { message: mensaje, content: b64 };
  if (sha) cuerpo.sha = sha;
  const r = await fetch(url, {
    method: "PUT",
    headers: { ...cabecerasGithub(env.GITHUB_TOKEN), "Content-Type": "application/json" },
    body: JSON.stringify(cuerpo),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(`GitHub PUT ${r.status}: ${t.slice(0, 200)}`);
  }
  return r.json();
}

function leerJson(texto, porDefecto) {
  if (!texto) return porDefecto;
  try {
    const d = JSON.parse(texto);
    return d && typeof d === "object" ? d : porDefecto;
  } catch (e) {
    return porDefecto;
  }
}

// ---------- validacion de alertas ----------
function limpiarAlertas(lista) {
  if (!Array.isArray(lista)) return null;
  const out = [];
  for (const x of lista) {
    const ean = String(x == null ? "" : x).trim();
    if (!/^\d{6,14}$/.test(ean)) continue;      // EAN de verdad, no basura
    if (!out.includes(ean)) out.push(ean);
    if (out.length >= MAX_ALERTAS) break;
  }
  return out;
}

// Valida el codigo contra `usuarios_alertas.json` del repo. Devuelve null si
// esta bien o una Response con el error (401/500) si no.
// El hash se lee EN CADA pedido: si se regenera un codigo, vale enseguida.
async function validarCodigo(codigo, env) {
  const repo = (env.REPO || REPO_DEFAULT).trim();
  const usuarios = leerJson((await leerArchivo(env, repo, "usuarios_alertas.json")).texto, { usuarios: {} });
  const esperado = usuarios.usuarios && usuarios.usuarios[codigo.usuario];
  if (!esperado) {
    return json({ ok: false, error: "Usuario desconocido" }, 401);
  }
  const calculado = await sha256Hex(codigo.secreto);
  if (!igualSeguro(String(esperado).toLowerCase(), calculado)) {
    return json({ ok: false, error: "Codigo de acceso invalido" }, 401);
  }
  return null;
}

// Alta de una cuenta creada en un portable. El código nunca se guarda:
// solo su sha256 en usuarios_alertas.json. Es idempotente con el mismo código.
async function registrarCuenta(request, env) {
  let cuerpo;
  try { cuerpo = await request.json(); }
  catch (e) { return json({ ok: false, error: "Cuerpo no es JSON" }, 400); }
  const usuario = String((cuerpo && cuerpo.usuario) || "").trim().toLowerCase();
  if (!/^[a-z0-9._]{3,32}$/.test(usuario)) {
    return json({ ok: false, error: "Usuario invalido (3 a 32 letras, numeros, punto o guion bajo)" }, 400);
  }
  const codigo = partirCodigo(cuerpo && cuerpo.codigo);
  if (!codigo || codigo.usuario !== usuario || codigo.secreto.length < 16) {
    return json({ ok: false, error: "Codigo de acceso invalido para el usuario" }, 400);
  }
  const hash = await sha256Hex(codigo.secreto);
  const repo = (env.REPO || REPO_DEFAULT).trim();
  for (let intento = 0; intento < 2; intento++) {
    const actual = await leerArchivo(env, repo, "usuarios_alertas.json");
    const datos = leerJson(actual.texto, { usuarios: {} });
    datos.usuarios = datos.usuarios || {};
    const previo = datos.usuarios[usuario];
    if (previo) {
      if (String(previo).toLowerCase() === hash) return json({ ok: true, usuario, ya_existia: true });
      return json({ ok: false, error: "Ese usuario ya esta registrado en otra PC" }, 409);
    }
    datos.usuarios[usuario] = hash;
    if (!datos.nota) datos.nota = "sha256 de cada codigo de acceso; el Worker lo lee de aca";
    try {
      await escribirArchivo(env, repo, "usuarios_alertas.json",
        JSON.stringify(datos, null, 1) + "\n", actual.sha, `Alta de cuenta ${usuario}`);
      return json({ ok: true, usuario });
    } catch (e) {
      if (!String(e.message).includes("409") || intento) throw e;
    }
  }
  return json({ ok: false, error: "No se pudo guardar el alta" }, 500);
}

function usuarioMaestro(usuario, env) {
  const lista = String(env.SYNC_MASTER_USERS || "juanserra").split(",")
    .map((x) => x.trim().toLowerCase()).filter(Boolean);
  return lista.includes(String(usuario || "").toLowerCase());
}

async function procesarAlertas(request, env) {
  let cuerpo;
  try {
    cuerpo = await request.json();
  } catch (e) {
    return json({ ok: false, error: "Cuerpo no es JSON" }, 400);
  }
  const codigo = partirCodigo(cuerpo && cuerpo.codigo);
  if (!codigo) {
    return json({ ok: false, error: "Falta o es invalido el codigo de acceso" }, 400);
  }
  const errorCodigo = await validarCodigo(codigo, env);
  if (errorCodigo) return errorCodigo;
  const alertas = limpiarAlertas(cuerpo.alertas);
  if (!alertas) {
    return json({ ok: false, error: "Falta la lista de alertas" }, 400);
  }

  const repo = (env.REPO || REPO_DEFAULT).trim();
  const archivo = (env.ARCHIVO || ARCHIVO_DEFAULT).trim();

  // 1. Releer el archivo e reemplazar SOLO las alertas de este usuario.
  const actual = await leerArchivo(env, repo, archivo);
  const datos = leerJson(actual.texto, { usuarios: {}, actualizado: null });
  datos.usuarios = datos.usuarios || {};
  datos.usuarios[codigo.usuario] = {
    alertas,
    actualizado: new Date().toISOString(),
  };
  datos.actualizado = new Date().toISOString();
  const texto = JSON.stringify(datos, null, 1) + "\n";

  try {
    await escribirArchivo(
      env, repo, archivo, texto, actual.sha,
      `Alertas de ${codigo.usuario}: ${alertas.length} producto(s)`
    );
  } catch (e) {
    // 409 = alguien commiteo al mismo tiempo. Se reintenta una vez con el sha
    // nuevo: dos personas desde el mismo paquete no es comun, pero no se pierde.
    if (!String(e.message).includes("409")) throw e;
    const otra = await leerArchivo(env, repo, archivo);
    const d2 = leerJson(otra.texto, { usuarios: {} });
    d2.usuarios = d2.usuarios || {};
    d2.usuarios[codigo.usuario] = { alertas, actualizado: new Date().toISOString() };
    d2.actualizado = new Date().toISOString();
    await escribirArchivo(
      env, repo, archivo, JSON.stringify(d2, null, 1) + "\n", otra.sha,
      `Alertas de ${codigo.usuario}: ${alertas.length} producto(s)`
    );
  }

  return json({ ok: true, usuario: codigo.usuario, alertas: alertas.length });
}

// Confirmaciones del autoactualizador portable. Se guardan en un archivo
// aparte, también con el hash del código de acceso (nunca el código).
async function procesarConfirmacion(request, env) {
  let cuerpo;
  try { cuerpo = await request.json(); }
  catch (e) { return json({ ok: false, error: "Cuerpo no es JSON" }, 400); }
  const codigo = partirCodigo(cuerpo && cuerpo.codigo);
  if (!codigo) return json({ ok: false, error: "Falta o es invalido el codigo de acceso" }, 400);
  const errorCodigo = await validarCodigo(codigo, env);
  if (errorCodigo) return errorCodigo;
  const ev = cuerpo.evento && typeof cuerpo.evento === "object" ? cuerpo.evento : null;
  if (!ev) return json({ ok: false, error: "Falta el evento" }, 400);
  const estados = ["pendiente", "descargando", "verificado", "instalado", "fallo"];
  if (!estados.includes(ev.estado)) return json({ ok: false, error: "Estado desconocido" }, 400);
  if (!/^\d+\.\d+\.\d+$/.test(String(ev.version || ""))) return json({ ok: false, error: "Version invalida" }, 400);
  const repo = (env.REPO || REPO_DEFAULT).trim();
  const archivo = "actualizaciones_confirmadas.json";
  const actual = await leerArchivo(env, repo, archivo);
  const datos = leerJson(actual.texto, { usuarios: {}, actualizado: null });
  datos.usuarios = datos.usuarios || {};
  const previo = datos.usuarios[codigo.usuario] || { eventos: [] };
  const evento = {
    event_id: String(ev.event_id || "").slice(0, 80),
    version: String(ev.version).slice(0, 30),
    edition: ev.edition === "developer" ? "developer" : "client",
    estado: ev.estado,
    sha256: /^[a-f0-9]{64}$/i.test(String(ev.sha256 || "")) ? String(ev.sha256).toLowerCase() : null,
    ts: String(ev.ts || new Date().toISOString()).slice(0, 40),
    device_id: String(ev.device_id || "").slice(0, 80) || null,
    recibido: new Date().toISOString(),
  };
  let eventos = Array.isArray(previo.eventos) ? previo.eventos : [];
  eventos = eventos.filter((x) => !evento.event_id || x.event_id !== evento.event_id);
  eventos.push(evento);
  if (eventos.length > 60) eventos = eventos.slice(-60);
  datos.usuarios[codigo.usuario] = { actualizado: evento.recibido, eventos };
  datos.actualizado = evento.recibido;
  await escribirArchivo(env, repo, archivo, JSON.stringify(datos, null, 2),
    actual.sha, `Actualizacion confirmada: ${codigo.usuario} ${evento.version}`);
  return json({ ok: true, recibido: evento.recibido });
}

// ---------- buzón de sincronización en un repo GitHub privado ----------
// El Worker no aplica los datos de cuenta: guarda un archivo por evento en
// `Jhonn1305/marketmax-sync` (privado) hasta que la PC maestra los retira con
// /sync/pull y los confirma con /sync/ack.
const SYNC_REPO_DEFAULT = "Jhonn1305/marketmax-sync";

function syncRepo(env) { return String(env.SYNC_REPO || SYNC_REPO_DEFAULT).trim(); }
function syncToken(env) { return env.SYNC_GITHUB_TOKEN || env.GITHUB_TOKEN; }
function syncPath(usuario, eventId) {
  return "sync/" + encodeURIComponent(usuario) + "/" + encodeURIComponent(eventId) + ".json";
}

async function leerSync(env, repo, archivo) {
  const r = await fetch(`https://api.github.com/repos/${repo}/contents/${archivo}`, {
    headers: cabecerasGithub(syncToken(env)),
  });
  if (r.status === 404) return { texto: null, sha: null };
  if (!r.ok) throw new Error(`GitHub GET ${r.status}`);
  const d = await r.json();
  const bin = atob(d.content.replace(/\n/g, ""));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return { texto: new TextDecoder().decode(bytes), sha: d.sha };
}

async function escribirSync(env, repo, archivo, texto, mensaje) {
  const url = `https://api.github.com/repos/${repo}/contents/${archivo}`;
  const b64 = btoa(unescape(encodeURIComponent(texto)));
  const r = await fetch(url, {
    method: "PUT",
    headers: { ...cabecerasGithub(syncToken(env)), "Content-Type": "application/json" },
    body: JSON.stringify({ message: mensaje, content: b64 }),
  });
  // 422/409: el archivo ya existe (event_id idempotente). No se pisa.
  if (r.ok || r.status === 422 || r.status === 409) return true;
  return false;
}

async function borrarSync(env, repo, archivo) {
  const actual = await leerSync(env, repo, archivo);
  if (!actual.sha) return true;
  const url = `https://api.github.com/repos/${repo}/contents/${archivo}`;
  const r = await fetch(url, {
    method: "DELETE",
    headers: { ...cabecerasGithub(syncToken(env)), "Content-Type": "application/json" },
    body: JSON.stringify({ message: "sync: evento confirmado", sha: actual.sha }),
  });
  return r.ok || r.status === 404;
}

async function validarSync(request, env) {
  if (!syncToken(env)) return { error: json({ ok: false, error: "Sync no configurado: falta token de GitHub" }, 503) };
  let cuerpo;
  try { cuerpo = await request.json(); }
  catch (e) { return { error: json({ ok: false, error: "Cuerpo no es JSON" }, 400) }; }
  const codigo = partirCodigo(cuerpo && cuerpo.codigo);
  if (!codigo) return { error: json({ ok: false, error: "Falta o es invalido el codigo de acceso" }, 400) };
  const errorCodigo = await validarCodigo(codigo, env);
  if (errorCodigo) return { error: errorCodigo };
  return { cuerpo, usuario: codigo.usuario };
}

async function procesarSyncPush(request, env) {
  const v = await validarSync(request, env);
  if (v.error) return v.error;
  const eventos = Array.isArray(v.cuerpo.events) ? v.cuerpo.events : null;
  if (!eventos) return json({ ok: false, error: "Falta events" }, 400);
  if (eventos.length > 200) return json({ ok: false, error: "Maximo 200 eventos por lote" }, 413);
  const repo = syncRepo(env);
  const aceptados = [];
  for (const ev of eventos) {
    if (!ev || typeof ev !== "object") continue;
    const id = String(ev.event_id || "");
    const entidad = String(ev.entity_id || "");
    if (!/^[A-Za-z0-9_-]{1,90}$/.test(id) || !entidad || entidad.length > 120) continue;
    const payload = JSON.stringify({
      event_id: id,
      device_id: String(ev.device_id || "").slice(0, 90),
      account_id: v.usuario,
      kind: String(ev.kind || "state").slice(0, 30),
      entity_id: entidad,
      op: ev.op === "delete" ? "delete" : "put",
      payload: ev.payload && typeof ev.payload === "object" ? ev.payload : { key: entidad, value: null },
      client_ts: String(ev.client_ts || new Date().toISOString()).slice(0, 40),
      base_hash: String(ev.base_hash || "").slice(0, 80),
      state_hash: String(ev.state_hash || "").slice(0, 80),
      received_at: new Date().toISOString(),
    });
    if (payload.length > 131072) continue;
    const bien = await escribirSync(env, repo, syncPath(v.usuario, id), payload,
      `sync: evento ${v.usuario} ${id.slice(0, 20)}`);
    if (bien) aceptados.push(id);
  }
  return json({ ok: true, aceptados });
}

async function procesarSyncPull(request, env) {
  const v = await validarSync(request, env);
  if (v.error) return v.error;
  const limite = Math.max(1, Math.min(200, parseInt(v.cuerpo.limite || "200", 10) || 200));
  const repo = syncRepo(env);
  const todas = v.cuerpo.todas === true && usuarioMaestro(v.usuario, env);
  if (todas) {
    const r = await fetch(`https://api.github.com/repos/${repo}/contents/sync`, {
      headers: cabecerasGithub(syncToken(env)),
    });
    if (r.status === 404) return json({ ok: true, events: [], cursor: null, list_complete: true, todas: true });
    if (!r.ok) return json({ ok: false, error: `GitHub list ${r.status}` }, 502);
    const dirs = await r.json();
    const events = [];
    for (const dir of (Array.isArray(dirs) ? dirs : [])) {
      if (!dir || dir.type !== "dir" || events.length >= limite) continue;
      const rr = await fetch(`https://api.github.com/repos/${repo}/contents/${dir.path}`, {
        headers: cabecerasGithub(syncToken(env)),
      });
      if (!rr.ok) continue;
      const archivos = await rr.json();
      for (const archivo of (Array.isArray(archivos) ? archivos : [])) {
        if (events.length >= limite) break;
        if (!archivo || archivo.type !== "file" || !String(archivo.name).endsWith(".json")) continue;
        try {
          const actual = await leerSync(env, repo, archivo.path);
          if (!actual.texto) continue;
          const ev = JSON.parse(actual.texto);
          ev.account_id = ev.account_id || decodeURIComponent(dir.name);
          events.push(ev);
        } catch (e) { /* ignorar basura */ }
      }
    }
    return json({ ok: true, events, cursor: null, list_complete: events.length < limite, todas: true });
  }
  const dir = "sync/" + encodeURIComponent(v.usuario);
  const r = await fetch(`https://api.github.com/repos/${repo}/contents/${dir}`, {
    headers: cabecerasGithub(syncToken(env)),
  });
  if (r.status === 404) return json({ ok: true, events: [], cursor: null, list_complete: true });
  if (!r.ok) return json({ ok: false, error: `GitHub list ${r.status}` }, 502);
  const archivos = await r.json();
  const events = [];
  for (const archivo of (Array.isArray(archivos) ? archivos : []).slice(0, limite)) {
    if (!archivo || archivo.type !== "file" || !String(archivo.name).endsWith(".json")) continue;
    try {
      const actual = await leerSync(env, repo, archivo.path);
      if (actual.texto) events.push(JSON.parse(actual.texto));
    } catch (e) { /* ignorar basura */ }
  }
  return json({ ok: true, events, cursor: null, list_complete: events.length < limite });
}

async function procesarSyncAck(request, env) {
  const v = await validarSync(request, env);
  if (v.error) return v.error;
  const repo = syncRepo(env);
  const todas = v.cuerpo.todas === true && usuarioMaestro(v.usuario, env);
  if (todas) {
    const items = Array.isArray(v.cuerpo.items) ? v.cuerpo.items : [];
    let borrados = 0;
    for (const it of items) {
      if (!it) continue;
      const usuario = String(it.usuario || it.account_id || "").toLowerCase();
      const id = String(it.id || it.event_id || "");
      if (!/^[a-z0-9._-]{1,90}$/.test(usuario) || !/^[A-Za-z0-9_-]{1,90}$/.test(id)) continue;
      if (await borrarSync(env, repo, syncPath(usuario, id))) borrados++;
    }
    return json({ ok: true, borrados, todas: true });
  }
  const ids = Array.isArray(v.cuerpo.ids) ? v.cuerpo.ids : [];
  let borrados = 0;
  for (const id0 of ids) {
    const id = String(id0 || "");
    if (!/^[A-Za-z0-9_-]{1,90}$/.test(id)) continue;
    if (await borrarSync(env, repo, syncPath(v.usuario, id))) borrados++;
  }
  return json({ ok: true, borrados });
}

async function leerAlertas(url, env) {
  const usuario = (url.searchParams.get("usuario") || "").toLowerCase();
  const repo = (env.REPO || REPO_DEFAULT).trim();
  const archivo = (env.ARCHIVO || ARCHIVO_DEFAULT).trim();
  const datos = leerJson((await leerArchivo(env, repo, archivo)).texto, { usuarios: {} });
  if (!usuario) return json({ ok: true, usuarios: Object.keys(datos.usuarios || {}) });
  const u = (datos.usuarios || {})[usuario];
  if (!u) return json({ ok: true, usuario, alertas: [] });
  return json({ ok: true, usuario, alertas: u.alertas || [], actualizado: u.actualizado || null });
}

// POST /probar  { codigo } -> manda un "pong" al chat privado de ese usuario.
//
// Este reemplaza al boton "Probar Telegram" del paquete, que dependia del
// tunel de la PC de Juan (apagada = "no llego"). Ahora lo manda el Worker,
// que esta siempre arriba. Necesita `TELEGRAM_TOKEN` como secreto del Worker
// y que el usuario tenga su chat asignado en `telegram_chats.json`.
async function probarTelegram(request, env) {
  let cuerpo;
  try {
    cuerpo = await request.json();
  } catch (e) {
    return json({ ok: false, error: "Cuerpo no es JSON" }, 400);
  }
  const codigo = partirCodigo(cuerpo && cuerpo.codigo);
  if (!codigo) {
    return json({ ok: false, error: "Falta o es invalido el codigo de acceso" }, 400);
  }
  const errorCodigo = await validarCodigo(codigo, env);
  if (errorCodigo) return errorCodigo;

  if (!env.TELEGRAM_TOKEN) {
    return json({ ok: false,
      error: "Falta configurar TELEGRAM_TOKEN en el Worker" }, 500);
  }
  const repo = (env.REPO || REPO_DEFAULT).trim();
  const chats = leerJson((await leerArchivo(env, repo, "telegram_chats.json")).texto, {});
  let chat = null;
  for (const [cid, v] of Object.entries(chats || {})) {
    if (String((v && v.usuario) || "").toLowerCase() === codigo.usuario) {
      chat = cid;
      break;
    }
  }
  if (!chat) {
    return json({ ok: false,
      error: "Todavia no tiene chat asignado: escribile /start al bot y avisale a Juan." }, 404);
  }

  // FRENO (seccion 74): 1 prueba por minuto por usuario. Con KV (binding
  // opcional, ver DESPLIEGUE.md): si no hay KV configurado, NO frena (el
  // boton del paquete igual tiene su cooldown en el cliente). El estado va
  // en `probar:<usuario>` con vencimiento a los 60 s.
  if (env.TASA) {
    try {
      const clave = "probar:" + codigo.usuario;
      const hasta = await env.TASA.get(clave);
      if (hasta && Number(hasta) > Date.now()) {
        const falta = Math.ceil((Number(hasta) - Date.now()) / 1000);
        return json({ ok: false, error: "Esperá " + falta + " s para volver a probar." }, 429);
      }
      await env.TASA.put(clave, String(Date.now() + 60000), { expirationTtl: 120 });
    } catch (e) { /* si KV falla, no frena */ }
  }

  const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chat,
      text: "✅ <b>MarketMax</b>\n\nEl bot quedó conectado.\n\n"
          + "Cada mañana, después de actualizar los precios, te va a escribir "
          + "acá si algún producto de tu campanita bajó de precio o tiene oferta.",
      parse_mode: "HTML",
    }),
  });
  const d = await r.json().catch(() => ({}));
  if (!d || !d.ok) {
    return json({ ok: false,
      error: (d && d.description) || "Telegram no aceptó el mensaje" }, 502);
  }
  return json({ ok: true, pong: true, chat: chat });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return opciones();

    if (!env.GITHUB_TOKEN) {
      return json({ ok: false, error: "Falta configurar GITHUB_TOKEN en el Worker" }, 500);
    }

    try {
      if (url.pathname === "/salud" && request.method === "GET") {
        return json({ ok: true, salud: "MarketMax alertas" });
      }
      if (url.pathname === "/cuentas/registrar" && request.method === "POST") {
        return await registrarCuenta(request, env);
      }
      if (url.pathname === "/alertas" && request.method === "POST") {
        return await procesarAlertas(request, env);
      }
      if (url.pathname === "/alertas" && request.method === "GET") {
        return await leerAlertas(url, env);
      }
      if (url.pathname === "/actualizaciones/confirmar" && request.method === "POST") {
        return await procesarConfirmacion(request, env);
      }
      if (url.pathname === "/sync/push" && request.method === "POST") {
        return await procesarSyncPush(request, env);
      }
      if (url.pathname === "/sync/pull" && request.method === "POST") {
        return await procesarSyncPull(request, env);
      }
      if (url.pathname === "/sync/ack" && request.method === "POST") {
        return await procesarSyncAck(request, env);
      }
      if (url.pathname === "/probar" && request.method === "POST") {
        return await probarTelegram(request, env);
      }
      // DIAGNOSTICO (seccion 79): hace un fetch a atomoconviene desde la IP de
      // Cloudflare y devuelve el status. Sirve para saber si la salida de CF
      // pasa el bloqueo de IP del sitio (el tunel de casa anda porque la
      // salida es la PC; un fetch directo del Worker saldria desde CF).
      if (url.pathname === "/diagnostico/atomo" && request.method === "GET") {
        try {
          const r = await fetch("https://atomoconviene.com/atomo-ecommerce/833-ofertas",
            { headers: { "User-Agent": "Mozilla/5.0" } });
          const t = await r.text();
          return json({ ok: true, status: r.status, bytes: t.length });
        } catch (e) {
          return json({ ok: false, error: String(e && e.message ? e.message : e) }, 502);
        }
      }
      // PROXY FRAVEGA (solo POST /api/v2). La IP de GitHub Actions recibe 403
      // de Fravega; la salida de Cloudflare si pasa. Token en la ruta y secreto
      // FRAVEGA_PROXY_TOKEN en el Worker -> no es un proxy abierto.
      if (url.pathname.startsWith("/proxy-fravega/")) {
        const tokenEsperado = env.FRAVEGA_PROXY_TOKEN || "";
        if (!tokenEsperado) {
          return json({ ok: false, error: "proxy fravega no configurado" }, 404);
        }
        const resto = url.pathname.slice("/proxy-fravega/".length);
        if (!resto.startsWith(tokenEsperado)) return new Response("", { status: 403 });
        const ruta = resto.slice(tokenEsperado.length);
        if (ruta !== "/api/v2") return new Response("", { status: 400 });
        if (request.method !== "POST") return new Response("", { status: 405 });
        const cuerpo = await request.text();
        if (cuerpo.length > 200000) return new Response("", { status: 413 });
        try {
          const r = await fetch("https://www.fravega.com/api/v2", {
            method: "POST",
            headers: {
              "Content-Type": request.headers.get("Content-Type") || "application/json",
              "Accept": "application/json",
              "User-Agent": request.headers.get("User-Agent")
                || "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
              "Origin": "https://www.fravega.com",
              "Referer": "https://www.fravega.com/l/",
            },
            body: cuerpo,
          });
          return new Response(r.body, {
            status: r.status,
            headers: {
              "Content-Type": r.headers.get("content-type") || "application/json",
              "Cache-Control": "no-store",
            },
          });
        } catch (e) {
          return new Response("", { status: 502 });
        }
      }
      // PROXY DE ATOMO (seccion 81): "Atomo sin la PC".
      // La salida de Cloudflare pasa el bloqueo de IP de atomoconviene (medido
      // 4/4, seccion 80), asi que el Worker hace el fetch y devuelve el HTML.
      // Forma: GET /proxy/{token}{ruta}  (== /t/{token}{ruta} del proxy de
      // casa: el token va en la RUTA). Solo reenvia rutas de atomoconviene.com
      // que empiecen con /atomo-ecommerce/ -> no es un proxy abierto.
      // Token: env.ATOMO_PROXY_TOKEN (secreto del Worker, el mismo del proxy
      // de casa) o env.PROXY_TOKEN. Sin token configurado, 404.
      if (url.pathname.startsWith("/proxy/")) {
        const tokenEsperado = env.ATOMO_PROXY_TOKEN || env.PROXY_TOKEN || "";
        if (!tokenEsperado) return json({ ok: false, error: "proxy no configurado" }, 404);
        const resto = url.pathname.slice("/proxy/".length);
        if (!resto.startsWith(tokenEsperado)) return new Response("", { status: 403 });
        const ruta = resto.slice(tokenEsperado.length);
        if (!ruta.startsWith("/atomo-ecommerce/")) {
          return new Response("", { status: 400 });
        }
        const destino = "https://atomoconviene.com" + ruta + url.search;
        try {
          const r = await fetch(destino, {
            headers: {
              "User-Agent": request.headers.get("User-Agent")
                || "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
              "Accept": request.headers.get("Accept") || "text/html",
              "Accept-Language": "es-AR,es;q=0.9",
            },
          });
          if (r.status === 200 || r.status === 206) {
            return new Response(await r.text(), {
              status: 200,
              headers: { "Content-Type": "text/html; charset=utf-8",
                         "Cache-Control": "no-store" },
            });
          }
          return new Response("", { status: r.status === 429 || r.status >= 500 ? r.status : 502 });
        } catch (e) {
          return new Response("", { status: 502 });
        }
      }
      return json({ ok: false, error: "No existe" }, 404);
    } catch (e) {
      return json({ ok: false, error: String(e && e.message ? e.message : e) }, 500);
    }
  },
};
