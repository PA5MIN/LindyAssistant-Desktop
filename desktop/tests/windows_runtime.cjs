'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const [python,resources,home] = process.argv.slice(2);
const {Runtime,issue} = require(path.join(resources,'app','runtime.cjs'));
const runtime = new Runtime(python,path.join(resources,'core','bridge.py'),home);
const packet = (action,args={}) => ({action,workspace:'demo',args});
const ask = async (action,args={}) => {
  const result = await runtime.send({request:packet(action,args)});
  if (!result.ok) throw Error(result.error);
  return result.value;
};

function tools(config,requests) {
  const input = requests.map(([name,args],i) => JSON.stringify({
    jsonrpc:'2.0',id:i+1,method:'tools/call',params:{
      name,arguments:args,_meta:{'io.modelcontextprotocol/protocolVersion':'2026-07-28',
        'io.modelcontextprotocol/clientCapabilities':{}}}
  })).join('\n')+'\n';
  const child = spawnSync(config.command,config.args,{env:{...process.env,...config.env},
    input,encoding:'utf8',timeout:20000,windowsHide:true});
  assert.equal(child.status,0);
  const result = child.stdout.trim().split('\n').map(s=>JSON.parse(s));
  assert.equal(result.length,requests.length);
  return result;
}

async function main() {
  const sample = await ask('start');
  assert.equal(sample.pending,3);
  assert.equal(sample.total,27);
  const request = packet('issue',{name:'Synthetic',scopes:['read','propose'],format:'json'});
  const refused = await issue(runtime,{copy(){throw Error('synthetic failure');}},request);
  assert.equal(refused.error,'clipboard_failed');
  assert.equal((await ask('agents')).agents.length,0);
  let config;
  const grant = await issue(runtime,{copy(text){config=Object.values(JSON.parse(text).mcpServers)[0];}},request);
  assert(grant.ok && grant.value.toolCount===4 && !JSON.stringify(grant).includes('lindy_mcp_'));
  assert.equal(config.command,python);
  assert.equal(config.env.LINDY_DESKTOP_HOME,home);
  const info = {id:grant.value.id,token:config.env.LINDY_DESKTOP_TOKEN};
  const toml = runtime.configuration(info,'toml');
  const check = 'import json,sys,tomllib; v=next(iter(tomllib.loads(sys.stdin.read())["mcp_servers"].values())); print(json.dumps(v))';
  const parsed = spawnSync(python,['-I','-B','-S','-X','utf8','-c',check],{input:toml,encoding:'utf8',windowsHide:true});
  assert(JSON.stringify(JSON.parse(parsed.stdout)) === JSON.stringify(config),'TOML and JSON differ');
  const [hit] = tools(config,[['memory_search',{query:'蓝调时刻'}]]);
  const {id} = hit.result.structuredContent.items[0];
  const [original,related,draft,blocked] = tools(config,[
    ['memory_get',{id}],['memory_related',{id}],
    ['memory_propose',{title:'核验候选',topic:'测试',content:'在本机审核。'}],['memory_evidence',{id}]
  ]);
  assert(original.result.structuredContent.conditions.length > 0);
  assert(related.result.structuredContent.items.length > 0);
  assert.equal(blocked.error.code,-32602);
  const proposed = draft.result.structuredContent;
  assert.equal(proposed.status,'candidate');
  assert.equal((await ask('refresh')).pending,4);
  const lookup = [['memory_get',{id:proposed.id}]];
  assert(tools(config,lookup)[0].result.isError);
  const preview = await ask('get',{id:proposed.id});
  await ask('approve',{id:preview.id,revision:preview.revision});
  assert.equal(tools(config,lookup)[0].result.structuredContent.status,'active');
  await ask('revoke',{id:grant.value.id});
  assert.equal(tools(config,lookup)[0].error.code,-33000);
  runtime.disconnect();
  assert.equal((await ask('start')).pending,3);
  console.log('Passed configuration round-trip, failed-copy revocation, scoped search/get/related, proposal approval, restart and revocation.');
}

main().catch(err => {console.error(err.message.slice(0,170));process.exitCode=1;}).finally(()=>runtime.disconnect());
