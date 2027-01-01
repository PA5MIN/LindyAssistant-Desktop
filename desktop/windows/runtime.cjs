'use strict';
const {spawn, execFile} = require('node:child_process');
const path = require('node:path');

const failed = error => ({ok:false, error});
const switches = ['-I', '-B', '-S', '-X', 'utf8', '-u'];
const protocols = ['2026-07-28', '2025-11-25'];

class Runtime {
  constructor(python, bridge, home) {
    this.python = python;
    this.args = [...switches, bridge];
    this.options = {cwd:path.dirname(bridge), windowsHide:true, env:{LINDY_DESKTOP_HOME:home}};
    for (const key of ['SystemRoot','USERPROFILE','APPDATA','LOCALAPPDATA','TMP','TEMP','HOME','TMPDIR','LANG']) {
      if (process.env[key]) this.options.env[key] = process.env[key];
    }
    this.queue = Promise.resolve();
  }

  send(packet) {
    const input = Buffer.from(JSON.stringify(packet) + '\n');
    if (input.length > 1048576) return Promise.resolve(failed('frame_limit'));
    this.queue = this.queue.then(() => this.exchange(input)).catch(() => failed('engine_interrupted'));
    return this.queue;
  }

  connect() {
    const child = spawn(this.python, [...this.args, '--serve'], {...this.options,stdio:['pipe','pipe','ignore']});
    this.child = child;
    const lost = () => this.disconnect(child);
    child.on('error', lost);
    child.on('close', lost);
    child.stdin.on('error', lost);
    child.stdout.on('error', lost);
    child.stdout.on('data', chunk => {
      if (child !== this.child) return;
      const reply = this.reply;
      if (!reply) return lost();
      this.size += chunk.length;
      if (this.size > 48 * 1024 * 1024) return this.disconnect(child,'frame_limit');
      this.parts.push(chunk);
      const end = chunk.indexOf(10);
      if (end === -1) return;
      if (end !== chunk.length-1) return lost();
      try {
        const response = JSON.parse(Buffer.concat(this.parts).toString('utf8'));
        this.reply = null;
        this.parts = [];
        reply(response);
      } catch { lost(); }
    });
  }

  exchange(input) {
    return new Promise(resolve => {
      if (!this.child) this.connect();
      this.parts = [];
      this.size = 0;
      this.reply = resolve;
      this.child.stdin.write(input);
    });
  }

  disconnect(child = this.child, error = 'engine_interrupted') {
    if (!child || child !== this.child) return;
    this.child = null;
    child.stdin.destroy();
    child.stdout.destroy();
    this.parts = [];
    this.reply?.(failed(error));
    this.reply = null;
  }

  configuration(grant, format) {
    const command = this.python, args = [...this.args, '--mcp'];
    const env = {LINDY_DESKTOP_TOKEN:grant.token,LINDY_DESKTOP_HOME:this.options.env.LINDY_DESKTOP_HOME};
    const name = 'lindy-' + grant.id.slice(0,8);
    if (format === 'json') return JSON.stringify({mcpServers:{[name]:{command,args,env}}}, null, 2);
    const quote = value => JSON.stringify(value).replaceAll('\x7f','\\u007f');
    const lines = Object.entries(env).map(([key,value]) => key + ' = ' + quote(value)).join('\n');
    return `[mcp_servers.${name}]\ncommand = ${quote(command)}\nargs = ${quote(args)}\n\n[mcp_servers.${name}.env]\n${lines}\n`;
  }

  async probe(grant) {
    const _meta = {'io.modelcontextprotocol/protocolVersion':protocols[0],'io.modelcontextprotocol/clientCapabilities':{}};
    const lines = [
      {id:1,method:'server/discover',params:{_meta}},
      {id:2,method:'tools/list',params:{_meta}},
      {id:3,method:'initialize',params:{protocolVersion:protocols[1],capabilities:{},clientInfo:{name:'Lindy',version:'1'}}},
      {method:'notifications/initialized'},
      {id:4,method:'tools/list',params:{}}
    ].map(item => JSON.stringify({jsonrpc:'2.0',...item})).join('\n') + '\n';
    const stdout = await new Promise((resolve,reject) => {
      const child = execFile(this.python,[...this.args,'--mcp'],{
        ...this.options,timeout:15000,env:{...this.options.env,LINDY_DESKTOP_TOKEN:grant.token}
      },(error,output) => error ? reject(error) : resolve(output));
      child.stdin.on('error',reject);
      child.stdin.end(lines);
    });
    const entries = stdout.trim().split('\n').map(line => JSON.parse(line));
    const replies = new Map(entries.map(row => [row.id,row.result]));
    const expected = ['memory_get','memory_related','memory_search'];
    if (grant.scopes.includes('propose')) expected.push('memory_propose');
    if (grant.scopes.includes('evidence')) expected.push('memory_evidence');
    if (grant.scopes.includes('tasks')) expected.push('task_resume','task_checkpoint');
    if (entries.length !== 4 || !replies.get(1).supportedVersions.includes(protocols[0]) ||
        replies.get(3).protocolVersion !== protocols[1]) return 0;
    for (const id of [1,2]) {
      const result = replies.get(id);
      if (result.resultType !== 'complete' || result.ttlMs !== 0 || result.cacheScope !== 'private') return 0;
    }
    for (const id of [2,4]) {
      const tools = replies.get(id).tools.map(t => t.name).sort();
      if (JSON.stringify(tools) !== JSON.stringify(expected.sort())) return 0;
    }
    return expected.length;
  }
}

class Clipboard {
  constructor(python, window) {
    this.python = python;
    this.window = window;
  }

  run(action, input) {
    const hwnd = this.window.getNativeWindowHandle().readBigUInt64LE().toString();
    const args = [...switches,path.join(__dirname,'clipboard_win.py'),hwnd,action];
    return new Promise((resolve,reject) => {
      const child = execFile(this.python,args,{timeout:3500,windowsHide:true},
        (error,out) => error ? reject(error) : resolve(out.trim()));
      child.stdin.on('error',reject);
      child.stdin.end(input);
    });
  }

  async copy(text) {
    const sequence = await this.run('copy',text);
    if (!/^[1-9]\d*$/.test(sequence)) throw Error('clipboard_failed');
    clearTimeout(this.timer);
    this.sequence = sequence;
    this.timer = setTimeout(() => this.clear(),60000);
  }

  async clear() {
    clearTimeout(this.timer);
    if (!this.sequence) return;
    const sequence = this.sequence;
    this.sequence = null;
    try { await this.run('clear',sequence); } catch {}
  }
}

async function issue(runtime,clipboard,request) {
  const format = request.args?.format || 'json';
  if (!['json','toml'].includes(format)) return failed('invalid_request');
  const result = await runtime.send({request});
  if (!result.ok) return result;
  const grant = result.value;
  let error = 'mcp_check_failed';
  try {
    const toolCount = await runtime.probe(grant);
    if (!toolCount) throw Error(error);
    error = 'clipboard_failed';
    await clipboard.copy(runtime.configuration(grant,format));
    const {id,name,scopes,created,lastUsed} = grant;
    return {ok:true,value:{id,name,scopes,created,lastUsed,toolCount}};
  } catch {
    const revoked = await runtime.send({request:{action:'revoke',workspace:request.workspace,args:{id:grant.id}}});
    return failed(revoked.ok ? error : 'revoke_required');
  }
}
module.exports = {Clipboard,Runtime,issue,failed};
