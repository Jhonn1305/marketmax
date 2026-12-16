// Seccion 71: prueba del Worker de alertas sin red.
// Carga worker.js con una API de GitHub falsa (memoria) y comprueba:
//   - codigo valido -> guarda las alertas de ESE usuario, no toca las del otro
//   - codigo invalido -> 401 y no escribe
//   - usuario sin codigo -> 401
//   - CORS: OPTIONS responde 204 con Access-Control-Allow-Origin
//   - validation: EAN basura se descarta
import { pathToFileURL } from "node:url";
import { readFileSync } from "node:fs";

let fallas = 0;
function check(n, c, d = "") {
  if (c) console.log(`  OK    ${n}`);
  else { fallas++; console.log(`  FALLA ${n}   ${d}`); }
}

const crypto = await import("node:crypto");
// Node 24 ya trae globalThis.crypto (getter): no se puede reasignar.

// --- API de GitHub falsa ---
const store = {
  "usuarios_alertas.json": {
    usuarios: { mama: "0000000000000000000000000000000000000000000000000000000000000000" },
  },
  "alertas_usuarios.json": { usuarios: {} },
};
globalThis.fetch = async (url, init = {}) => {
  const u = String(url);
  if (u.includes("api.github.com") && u.includes("/contents/")) {
    const nombre = u.split("/contents/")[1];
    const metodo = (init.method || "GET").toUpperCase();
    if (metodo === "GET") {
      if (!store[nombre]) return new Response("{}", { status: 404 });
      const texto = JSON.stringify(store[nombre]);
      return new Response(JSON.stringify({
        content: Buffer.from(texto).toString("base64"), sha: "sha-" + nombre,
      }), { status: 200 });
    }
    if (metodo === "PUT") {
      store[nombre] = JSON.parse(Buffer.from(JSON.parse(init.body).content, "base64").toString("utf8"));
      return new Response(JSON.stringify({ content: {} }), { status: 200 });
    }
  }
  throw new Error("fetch inesperado: " + u);
};

const mod = await import(pathToFileURL("worker/alertas/worker.js").href);
const rand = crypto.webcrypto;
const secreto = "s3cr3t0";
const hash = crypto.createHash("sha256").update(secreto).digest("hex");
store["usuarios_alertas.json"] = { usuarios: { mama: hash, otro: "f".repeat(64) } };

const env = { GITHUB_TOKEN: "x", REPO: "r/r", ARCHIVO: "alertas_usuarios.json" };
const base = "https://worker.example";

async function pedir(metodo, ruta, cuerpo) {
  const r = await mod.default.fetch(new Request(base + ruta, {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  }), env);
  return { status: r.status, json: await r.json().catch(() => null),
           cors: r.headers.get("Access-Control-Allow-Origin") };
}

// 1. OPTIONS
const o = await mod.default.fetch(new Request(base + "/alertas", { method: "OPTIONS" }), env);
check("OPTIONS responde 204 con CORS", o.status === 204 && o.headers.get("Access-Control-Allow-Origin") === "*");

// 2. codigo valido guarda
const r1 = await pedir("POST", "/alertas", { codigo: "mama-" + secreto, alertas: ["7790001", "7790002", "basura", "7790001"] });
check("codigo valido -> ok", r1.status === 200 && r1.json.ok === true, JSON.stringify(r1));
check("guardó las 2 alertas validas", store["alertas_usuarios.json"].usuarios.mama.alertas.length === 2,
      JSON.stringify(store["alertas_usuarios.json"].usuarios));
check("descartó la basura y el duplicado",
      JSON.stringify(store["alertas_usuarios.json"].usuarios.mama.alertas) === JSON.stringify(["7790001", "7790002"]));

// 3. codigo invalido -> 401 y no escribe
const antes = JSON.stringify(store["alertas_usuarios.json"]);
const r2 = await pedir("POST", "/alertas", { codigo: "mama-mal", alertas: ["7790003"] });
check("codigo invalido -> 401", r2.status === 401 && r2.json.ok === false, JSON.stringify(r2));
check("no escribio con codigo malo", JSON.stringify(store["alertas_usuarios.json"]) === antes);

// 4. usuario desconocido -> 401
const r3 = await pedir("POST", "/alertas", { codigo: "nadie-" + secreto, alertas: ["7790003"] });
check("usuario desconocido -> 401", r3.status === 401);

// 5. sin codigo -> 400
const r4 = await pedir("POST", "/alertas", { alertas: ["7790003"] });
check("sin codigo -> 400", r4.status === 400);

// 6. GET muestra lo guardado
const r5 = await pedir("GET", "/alertas?usuario=mama");
check("GET devuelve las alertas del usuario", r5.json.alertas && r5.json.alertas.length === 2, JSON.stringify(r5));

// 7. reemplaza (no suma) las del usuario
const r6 = await pedir("POST", "/alertas", { codigo: "mama-" + secreto, alertas: ["7799999"] });
check("reemplaza la lista", r6.json.ok && store["alertas_usuarios.json"].usuarios.mama.alertas[0] === "7799999"
      && store["alertas_usuarios.json"].usuarios.mama.alertas.length === 1);

// 8. salud
const r7 = await pedir("GET", "/salud");
check("/salud", r7.status === 200 && r7.json.salud);

// 9. EL SECRETO PUEDE TENER "-" (token_urlsafe lo genera asi; 16/12:
//    "Usuario desconocido" con raderlycampos). Se parte por el PRIMER guion.
const secretoConGuion = "MwG-abc-DEF_123";
store["usuarios_alertas.json"].usuarios.conguion =
  crypto.createHash("sha256").update(secretoConGuion).digest("hex");
const r8 = await pedir("POST", "/alertas", {
  codigo: "conguion-" + secretoConGuion, alertas: ["7790001"],
});
check("secreto con guion: usuario se parte por el primer guion",
      r8.status === 200 && r8.json.ok === true && r8.json.usuario === "conguion",
      JSON.stringify(r8));

// 10. /probar (seccion 73): manda el pong al chat privado del usuario.
// Se falsifica Telegram: el Worker llama a api.telegram.org/sendMessage.
store["telegram_chats.json"] = {
  "1448333475": { "usuario": "juanserra", "tipo": "private" },
  "1552824062": { "usuario": "mama", "tipo": "private" },
};
let telegramLlamada = null;
const fetchAnterior = globalThis.fetch;
globalThis.fetch = async (url, init = {}) => {
  const u = String(url);
  if (u.includes("api.telegram.org")) {
    telegramLlamada = JSON.parse(init.body || "{}");
    return new Response(JSON.stringify({ ok: true, result: {} }), { status: 200 });
  }
  return fetchAnterior(url, init);
};
const envConTg = { ...env, TELEGRAM_TOKEN: "123:abc" };
const r9 = await mod.default.fetch(new Request(base + "/probar", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ codigo: "mama-" + secreto }),
}), envConTg).then(async (r) => ({ status: r.status, json: await r.json() }));
check("/probar manda al chat del usuario",
      r9.status === 200 && r9.json.ok && r9.json.pong === true
      && telegramLlamada && telegramLlamada.chat_id === "1552824062",
      JSON.stringify({ r9, telegramLlamada }));
check("/probar sin TELEGRAM_TOKEN avisa",
      (await pedir("POST", "/probar", { codigo: "mama-" + secreto })).status === 500);
check("/probar con codigo malo -> 401",
      (await pedir("POST", "/probar", { codigo: "mama-mal" })).status === 401);
store["telegram_chats.json"] = {};
const r10 = await mod.default.fetch(new Request(base + "/probar", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ codigo: "mama-" + secreto }),
}), envConTg).then(async (r) => ({ status: r.status, json: await r.json() }));
check("/probar sin chat asignado -> 404", r10.status === 404
      && String(r10.json.error || "").toLowerCase().includes("chat"), JSON.stringify(r10));

// 11. Freno con KV (seccion 74): el mismo usuario no puede repetir en 60 s.
store["telegram_chats.json"] = { "1552824062": { "usuario": "mama", "tipo": "private" } };
const kv = new Map();
const envKv = { ...envConTg, TASA: {
  get: async (k) => kv.get(k) || null,
  put: async (k, v) => { kv.set(k, v); },
} };
const primero = await mod.default.fetch(new Request(base + "/probar", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ codigo: "mama-" + secreto }),
}), envKv).then(async (r) => ({ status: r.status, json: await r.json() }));
const segundo = await mod.default.fetch(new Request(base + "/probar", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ codigo: "mama-" + secreto }),
}), envKv).then(async (r) => ({ status: r.status, json: await r.json() }));
check("primera prueba ok con KV", primero.status === 200 && primero.json.ok === true,
      JSON.stringify(primero));
check("segunda prueba seguida -> 429", segundo.status === 429
      && String(segundo.json.error || "").includes("Esper"), JSON.stringify(segundo));

console.log(`\nRESULTADO: ${fallas ? fallas + " FALLAS" : "TODO BIEN"}`);
process.exit(fallas ? 1 : 0);
