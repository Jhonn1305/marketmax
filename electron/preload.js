'use strict';
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('marketmaxDesktop', {
  onProgress: function (callback) {
    if (typeof callback !== 'function') return;
    ipcRenderer.on('mm-progress', function (_event, data) { callback(data); });
  },
  onError: function (callback) {
    if (typeof callback !== 'function') return;
    ipcRenderer.on('mm-error', function (_event, message) { callback(message); });
  },
  openDeveloperPanel: function () { ipcRenderer.send('mm-open-developer-panel'); },
  openTool: function (name) { ipcRenderer.send('mm-open-tool', name); },
  openDataFolder: function () { ipcRenderer.send('mm-open-data-folder'); },
  exitApp: function () { ipcRenderer.send('mm-exit-app'); },
  historial: function (ean) { return ipcRenderer.invoke('mm-historial', String(ean || '')); },
  onDatosActualizados: function (callback) {
    if (typeof callback !== 'function') return;
    ipcRenderer.on('mm-data-updated', function (_event, data) { callback(data || {}); });
  },
  onActualizacionEstado: function (callback) {
    if (typeof callback !== 'function') return;
    ipcRenderer.on('mm-update-status', function (_event, data) { callback(data || {}); });
  },
  onOutboxEstado: function (callback) {
    if (typeof callback !== 'function') return;
    ipcRenderer.on('mm-outbox-status', function (_event, data) { callback(data || {}); });
  }
});
