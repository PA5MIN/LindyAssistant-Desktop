'use strict';
const {app, BrowserWindow, Menu, dialog, ipcMain, nativeTheme, protocol, screen, session} = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const {Runtime, Clipboard, issue, failed} = require('./runtime.cjs');

const entry = 'lindy://desktop/index.html';
const actions = new Set([
  'start','refresh','signal','switch','browse','libraries','reconnect','newLibrary','rename','connect',
  'search','get','create','edit','correct','approve','reject','retract','waiting','compare','renew',
  'sources','permissions','scan','readPage','evidence','export','verify','restore','agents','issue','revoke','tasks'
]);
const panels = new Set(['connect','reconnect','export','verify','restore']);
const zip = [{name:'Lindy 备份',extensions:['zip']}];

function preferences(home) {
  const file = path.join(home,'preferences.json');
  let current = {theme:'dark',privacy:false,reduceMotion:false};
  function update(input) {
    const next = {...current};
    if (['light','dark','system'].includes(input.theme)) next.theme = input.theme;
    for (const key of ['reduceMotion','privacy']) {
      if (typeof input[key] === 'boolean') next[key] = input[key];
    }
    return next;
  }
  if (fs.existsSync(file)) current = update(JSON.parse(fs.readFileSync(file,'utf8')));
  nativeTheme.themeSource = current.theme;
  return args => {
    const next = update(args);
    if (JSON.stringify(next) !== JSON.stringify(current)) {
      fs.writeFileSync(file + '.tmp', JSON.stringify(next));
      fs.renameSync(file + '.tmp',file);
      nativeTheme.themeSource = next.theme;
      current = next;
    }
    return current;
  };
}

async function choose(win, action, args) {
  const folder = async () => {
    const result = await dialog.showOpenDialog(win,{title:'选择包含 pages 或 journals 的笔记库',properties:['openDirectory']});
    return result.filePaths[0];
  };
  if (action === 'connect' || action === 'reconnect') return {selected:await folder()};
  if (action === 'export') {
    const name = 'Lindy-' + new Date().toISOString().slice(0,10) + '.zip';
    const result = await dialog.showSaveDialog(win,{title:'保存到可信的私人目录',filters:zip,defaultPath:name});
    return {selected:result.filePath};
  }
  const result = await dialog.showOpenDialog(win,{title:'选择可信的 Lindy 备份',filters:zip,properties:['openFile']});
  const selected = result.filePaths[0];
  if (selected && action === 'restore' && args.external === true) {
    const graph = await folder();
    return graph ? {selected,graph} : {};
  }
  return {selected};
}

function menus(win, send) {
  const item = (label,cmd,accelerator) => ({label, accelerator, click:() => send(cmd)});
  const routes = ['atlas','library','inbox','timeline','sources','agents'];
  const view = ['记忆星图','全部记忆','待确认','时间线','笔记来源','Agent 连接'];
  const separator = {type:'separator'};
  win.setMenu(Menu.buildFromTemplate([
    {label:'文件(&F)',submenu:[
      item('新建记忆','new','Ctrl+N'),item('切换记忆库','workspaces','Ctrl+O'),
      item('连接笔记库','connect','Ctrl+Shift+O'),item('导出备份','backup','Ctrl+Shift+S'),
      separator,item('设置','settings','Ctrl+,'),{label:'退出',role:'close',accelerator:'Ctrl+W'}]},
    {label:'编辑(&E)',submenu:[
      ...['撤销','重做','剪切','复制','粘贴','全选'].map((label,i) =>
        ({label,role:['undo','redo','cut','copy','paste','selectAll'][i]})),
      separator,item('搜索记忆','search','Ctrl+K'), item('查找','search','Ctrl+F')]},
    {label:'视图(&V)',submenu:[
      ...view.map((label,i)=>item(label,routes[i],'Ctrl+'+(i+1))),separator,
      item('刷新','refresh','Ctrl+R'),item('居中星图','fit','Ctrl+0'),
      item('切换侧边栏','sidebar','Ctrl+B'),item('切换详情','inspector','Ctrl+Alt+I'),
      {label:'全屏',role:'togglefullscreen',accelerator:'F11'}]},
    {label:'帮助(&H)',submenu:[item('使用指南','help','F1'),item('关于 Lindy','about')]}
  ]));
}

async function launch({home, python, bridge, ui, testClipboard, pick = choose, visible = true}) {
  if (!path.isAbsolute(home)) throw Error('invalid_home');
  const shell = path.join(home,'Shell');
  fs.mkdirSync(shell,{recursive:true});
  app.setPath('userData',shell);
  app.setPath('sessionData',path.join(shell,'Session'));
  app.setAppUserModelId('org.lindyassistant.desktop');
  app.commandLine.appendSwitch('disable-background-networking');
  protocol.registerSchemesAsPrivileged([{scheme:'lindy',privileges:{standard:true,secure:true}}]);
  await app.whenReady();
  const settings = preferences(home);
  const browser = session.fromPartition('lindy-ui');
  browser.setPermissionRequestHandler((_web,_permission,cb) => cb(false));
  browser.setPermissionCheckHandler(() => false);
  browser.on('will-download',event => event.preventDefault());
  const mime = {'.html':'text/html','.css':'text/css','.js':'text/javascript'};
  const assets = new Map();
  for (const file of fs.readdirSync(ui)) {
    const type = mime[path.extname(file)];
    if (type) assets.set('lindy://desktop/' + file,{file:path.join(ui,file),type});
  }
  browser.protocol.handle('lindy',async request => {
    const asset = assets.get(request.url);
    if (!asset || request.method !== 'GET') return new Response('',{status:404});
    return new Response(await fs.promises.readFile(asset.file),
      {headers:{'Content-Type':asset.type+'; charset=UTF-8','X-Content-Type-Options':'nosniff'}});
  });
  browser.webRequest.onBeforeRequest((details,cb) => cb({cancel:!assets.has(details.url)}));
  const {width,height} = screen.getPrimaryDisplay().workAreaSize;
  const win = new BrowserWindow({
    title:'Lindy',width:Math.min(1440,width-32),height:Math.min(900,height-72),useContentSize:true,
    minWidth:Math.min(980,width),minHeight:Math.min(640,height),
    backgroundColor:'#101219',show:false,autoHideMenuBar:true,
    icon:path.join(__dirname,'icon.png'),
    webPreferences:{session:browser,preload:path.join(__dirname,'preload.cjs'),devTools:false,
      sandbox:true,nodeIntegration:false,contextIsolation:true,webSecurity:true,spellcheck:false,
      backgroundThrottling:visible,webviewTag:false,enableWebSQL:false}
  });
  const contents = win.webContents;
  const runtime = new Runtime(python,bridge,home);
  const clipboard = testClipboard || new Clipboard(python,win);
  let dirty = false, presenting = false, issuing = false, ready = false, closing = false;
  const send = name => { if (ready && !contents.isDestroyed()) contents.send('lindy:command',name); };
  if (process.platform === 'win32') menus(win,send);
  app.on('second-instance', () => {
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  });
  win.on('blur',() => send('deactivate'));
  win.on('focus',() => send('activate'));
  win.on('close',event => {
    event.preventDefault();
    if (closing) return;
    if (issuing || presenting) {
      return;
    }
    if (dirty && dialog.showMessageBoxSync(win,{type:'warning',message:'放弃未保存的修改？',
        buttons:['继续编辑','放弃并退出'],defaultId:0,cancelId:0,noLink:true}) !== 1) {
      return;
    }
    closing = true;
    Promise.resolve(clipboard.clear()).finally(() => {
      runtime.disconnect();
      win.destroy();
    });
  });
  win.on('closed',() => app.quit());
  contents.setWindowOpenHandler(() => ({action:'deny'}));
  contents.on('will-navigate',event => event.preventDefault());
  contents.on('will-attach-webview',event => event.preventDefault());
  contents.on('render-process-gone', () => {
    if (closing) return;
    dialog.showErrorBox('Lindy','界面意外关闭，请重新打开应用并检查最近一次保存。');
    dirty = false;
    win.close();
  });
  ipcMain.handle('lindy:request',async (event,request) => {
    if (closing || event.sender !== contents || event.senderFrame !== contents.mainFrame ||
        event.senderFrame?.url !== entry) return failed('untrusted_frame');
    try {
      const {action,args = {}} = request;
      if (action === 'draft') {
        dirty = args.dirty === true;
        return {ok:true,value:dirty};
      }
      if (action === 'preferences') return {ok:true,value:settings(args)};
      if (!actions.has(action)) return failed('unknown_action');
      if (panels.has(action)) {
        if (presenting) return failed('busy');
        presenting = true;
        try {
          const paths = await pick(win,action,args);
          if (!paths.selected) return failed('cancelled');
          return await runtime.send({request,...paths});
        } finally { presenting = false; }
      }
      if (action === 'issue') {
        if (issuing) return failed('busy');
        issuing = true;
        try { return await issue(runtime,clipboard,request); }
        finally { issuing = false; }
      }
      return await runtime.send({request});
    } catch { return failed('operation_failed'); }
  });
  await win.loadURL(entry);
  ready = true;
  if (visible) win.show();
  return win;
}

module.exports = {launch};
