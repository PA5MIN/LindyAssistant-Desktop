'use strict';
const {app,dialog} = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const {launch} = require('./shell.cjs');

const home = process.env.LINDY_DESKTOP_HOME || path.join(process.env.LOCALAPPDATA || path.join(app.getPath('home'),'AppData','Local'),'Lindy Desktop');
const root = path.dirname(__dirname);
async function start() {
  if (!path.isAbsolute(home)) throw Error('invalid_home');
  const shell = path.join(home,'Shell');
  fs.mkdirSync(shell,{recursive:true});
  app.setPath('userData',shell);
  if (!app.requestSingleInstanceLock()) return app.quit();
  await launch({home,python:path.join(root,'python','python.exe'),bridge:path.join(root,'core','bridge.py'),
                ui:path.join(__dirname,'ui')});
}
start().catch(() => {
  dialog.showErrorBox('Lindy','启动失败。请完整解压应用文件夹，并检查本机数据目录的读写权限。');
  app.quit();
});
