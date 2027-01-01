'use strict';
const {app} = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'../..');
const bundle = process.env.LINDY_TEST_RESOURCES;
const {launch} = require(bundle ? path.join(bundle,'app','shell.cjs') : '../windows/shell.cjs');
const out = path.join(root,'build','windows','ui');
const home = fs.mkdtempSync(path.join(process.env.LINDY_TEST_TEMP || app.getPath('temp'),'lindy-ui-'));
const ui = bundle ? path.join(bundle,'app','ui') : path.join(root,'desktop','ui');
const python = process.env.LINDY_TEST_PYTHON;
const bridge = bundle ? path.join(bundle,'core','bridge.py') : path.join(root,'desktop','bridge.py');
const testClipboard = {
  copy(value) {
    if (!value.includes('LINDY_DESKTOP_TOKEN') || !value.includes('--mcp')) throw Error('Bad configuration');
    this.formats.add(value.startsWith('{') ? 'json' : 'toml');
  },
  clear() {},
  formats:new Set()
};
const timeout = setTimeout(() => { console.error('Timeout'); app.exit(1); },120000);

async function main() {
  fs.mkdirSync(out,{recursive:true});
  const archive = path.join(home,'check.zip');
  const library = path.join(home,'独立 记忆库');
  const win = await launch({home:library,python,bridge,ui,testClipboard,visible:false,
    pick:async (_,key) => ['export','verify','restore'].includes(key) ? {selected:archive} : {}});
  const web = win.webContents;
  web.on('console-message',async event => {
    const message = event.message;
    if (!message?.startsWith('lindy-screen ')) return;
    const data = JSON.parse(message.slice(13));
    if (data.width) win.setContentSize(data.width,data.height);
    if (data.name && /^[A-Za-z-]+$/.test(data.name)) {
      const image = await web.capturePage();
      fs.writeFileSync(path.join(out,data.name+'.png'),image.toPNG());
    }
    await web.executeJavaScript('window.testReady = true');
  });
  win.setContentSize(1440,900);
  const hook = `
    const captureScreen = async args => {
      window.testReady = false;
      console.log("lindy-screen "+JSON.stringify(args));
      while(!window.testReady) await new Promise(resolve => setTimeout(resolve,30));
    };
    if (typeof process !== "undefined" || typeof require !== "undefined") throw Error("unsandboxed page");
    const denied = await window.lindyWindows.postMessage({action:"shell"});
    if (denied.error !== "unknown_action") throw Error("unexpected action");
  `;
  for (const script of ['visual','mac']) {
    win.setContentSize(1440,900);
    const body = fs.readFileSync(path.join(__dirname,script+'.js'),'utf8')
      .replaceAll('window.webkit.messageHandlers.snapshot.postMessage','captureScreen')
      .replaceAll('window.webkit.messageHandlers.lindy.postMessage','window.lindyWindows.postMessage');
    const answer = await web.executeJavaScript(`(async()=>{${hook}\n${body}})()`);
    console.log(answer);
    if (script === 'mac') {
      if (testClipboard.formats.size !== 2) throw Error('Missing config');
      const checks = await web.executeJavaScript(`(async()=>{
        const request=(action,args={})=>window.lindyWindows.postMessage({workspace:'personal',action,args});
        if (!document.documentElement.classList.contains('windows')) throw Error('No Windows style');
        if (!document.body.innerText.includes('Windows x64')) throw Error('No Windows version');
        const exported = await request('export');
        const verified = await request('verify');
        const restored = await request('restore',{name:'还原'});
        return [exported.ok,verified.ok,restored.ok,restored.value?.total===1];
      })()`);
      if (checks.includes(false)) throw Error('Backup tests failed '+checks);
      console.log('Windows settings, JSON, TOML, backup export, verification and restore passed');
    }
  }
  win.close();
  clearTimeout(timeout);
}

main().catch(error => {
  console.error(error.message.slice(0,520));
  app.exit(1);
});
