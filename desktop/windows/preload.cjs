'use strict';
const {contextBridge,ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('lindyWindows', {
  postMessage: packet => ipcRenderer.invoke('lindy:request',packet),
  listen: receive => {
    ipcRenderer.removeAllListeners('lindy:command');
    ipcRenderer.on('lindy:command', (_event, name) => receive(name));
  }
});
