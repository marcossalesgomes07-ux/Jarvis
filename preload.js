// Ponte segura entre a interface (página) e o app do PC.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('Desktop', {
  pill: on => ipcRenderer.send('pill', !!on),
  onPill: cb => ipcRenderer.on('pill', (_e, on) => cb(on)),
  maximizar: () => ipcRenderer.send('maximizar'),
  fechar: () => ipcRenderer.send('fechar'),
  autoStart: () => ipcRenderer.invoke('autostart:get'),
  setAutoStart: on => ipcRenderer.invoke('autostart:set', on),
});
