'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

function uuid() { return crypto.randomUUID(); }
function digest(text) { return crypto.createHash('sha256').update(String(text || '')).digest('hex'); }
function hashJson(v) { return digest(JSON.stringify(v === undefined ? null : v)); }

/**
 * Cola local por cuenta. Los cambios se guardan primero en la copia local
 * (cuentas.json vía MarketMax.exe) y después se encolan acá. Si la PC maestra
 * o el Worker no están, la cola queda en disco y se puede reintentar más tarde.
 */
class Outbox {
  constructor(dir) {
    this.dir = dir;
    this.file = path.join(dir, 'sync.json');
    this.data = this._leer();
  }

  _leer() {
    try {
      const d = JSON.parse(fs.readFileSync(this.file, 'utf8'));
      if (d && d.schema === 1 && Array.isArray(d.events)) return d;
    } catch (_) {}
    return { schema: 1, device_id: uuid(), events: [] };
  }

  _guardar() {
    fs.mkdirSync(this.dir, { recursive: true });
    const tmp = this.file + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify(this.data, null, 2), 'utf8');
    fs.renameSync(tmp, this.file);
  }

  /** Encola solo las claves que cambiaron. Reemplaza pendientes del mismo campo. */
  registrarEstado(cuenta, anterior, nuevo) {
    if (!cuenta || !nuevo || typeof nuevo !== 'object') return 0;
    anterior = anterior && typeof anterior === 'object' ? anterior : {};
    const claves = new Set([...Object.keys(anterior), ...Object.keys(nuevo)]);
    let n = 0;
    for (const key of claves) {
      const a = anterior[key], b = nuevo[key];
      if (JSON.stringify(a) === JSON.stringify(b)) continue;
      const existente = this.data.events.findIndex((e) => e.account_id === cuenta && e.entity_id === key && e.kind === 'state');
      const ev = {
        event_id: existente >= 0 ? this.data.events[existente].event_id : uuid(),
        device_id: this.data.device_id,
        account_id: cuenta,
        kind: 'state',
        entity_id: key,
        op: b === undefined ? 'delete' : 'put',
        payload: { key, value: b === undefined ? null : b },
        client_ts: new Date().toISOString(),
        base_hash: hashJson(a),
        state_hash: hashJson(b),
        intentos: existente >= 0 ? this.data.events[existente].intentos || 0 : 0,
      };
      if (existente >= 0) this.data.events[existente] = ev;
      else this.data.events.push(ev);
      n++;
    }
    if (n) {
      // Tope de seguridad: se conservan los cambios más nuevos.
      if (this.data.events.length > 5000) this.data.events = this.data.events.slice(-5000);
      this._guardar();
    }
    return n;
  }

  pendientes(cuenta) {
    return cuenta ? this.data.events.filter((e) => e.account_id === cuenta) : this.data.events.slice();
  }

  resumen() {
    const porCuenta = {};
    for (const e of this.data.events) porCuenta[e.account_id] = (porCuenta[e.account_id] || 0) + 1;
    return { device_id: this.data.device_id, total: this.data.events.length, por_cuenta: porCuenta };
  }

  /** Saca de la cola solo eventos que el servidor confirmó por event_id. */
  confirmar(ids) {
    const set = new Set(ids || []);
    const antes = this.data.events.length;
    this.data.events = this.data.events.filter((e) => !set.has(e.event_id));
    if (this.data.events.length !== antes) this._guardar();
    return antes - this.data.events.length;
  }
}

module.exports = { Outbox, digest };
