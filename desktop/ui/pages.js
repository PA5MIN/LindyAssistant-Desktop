"use strict";
let agentTab = "grants";
const pageTitle = (title, intro, actions = "") =>
  `<div class="page-title"><div class="grow"><h2>${esc(title)}</h2><p>${esc(intro)}</p></div>${actions}</div>`;
const group = (title, body) =>
  `<section class="group"><h3>${esc(title)}</h3><div class="group-body">${body}</div></section>`;
const option = (ic, name, help, control) => `<div class="option">${icon(ic,19)}
    <div class="grow"><b>${esc(name)}</b><p>${esc(help)}</p></div>${control}</div>`;
const toggle = (key, label) => `<input type="checkbox" class="toggle" role="switch" data-pref="${key}"
    aria-label="${label}" ${state.prefs[key] ? "checked" : ""}>`;
function renderSettings() {
  const theme = `<div class="segmented">${[["dark","深色"],["light","浅色"],["system","跟随系统"]].map(([k,v]) =>
    button("theme",v,"","segment",`data-key="${k}" aria-pressed="${state.prefs.theme === k}"`)).join("")}</div>`;
  return pageTitle("偏好设置", "外观设置应用到此设备上的所有记忆库。") +
    group("界面",option("sparkle","外观","星图与内容区使用同一配色。",theme) +
      option("activity","减少动态效果","关闭星点脉冲和视图过渡。也会跟随系统的减少动态效果设置。",toggle("reduceMotion","减少动态效果")) +
      option("shield","离开时隐藏内容","切换到其他应用时，遮住当前窗口。此设置不加密文件。",toggle("privacy","离开时隐藏内容"))) +
    group("当前记忆库",option("layers",activeLibrary().name, state.workspace === "demo" ? "示例数据与个人记忆独立保存。" :
        activeLibrary().external ? "已连接本机笔记目录，原文保持只读。" : "本机独立存储。",button("rename","重命名")) +
      option("agents","Agent 授权","查看此库的 MCP 访问范围，管理客户端连接。",button("agents","管理")) +
      option("sources","来源和权限","检查可以阅读或提炼的页面。",button("sources","查看"))) +
    group("备份与恢复",option("backup","导出备份","保存记忆、任务和权限。原始笔记、附件和 Agent 密钥另行保管。",button("backup","导出…")) +
      option("shield","验证备份","在临时目录重新打开存储并核对结构与内容校验值。",button("verify","选择备份…")) +
      option("restore","恢复到新库","保留当前库。外部笔记库恢复时需要再次选择原文件夹。",button("restore","恢复…"))) +
    group("关于",option("help","使用指南","星图、证据、候选确认和快捷键。",button("help","打开")) +
      option("local","Lindy " + state.version,(windowsHost ? "Windows x64" : "Apple Silicon") + " · 本地运行 · GPL-3.0-only",button("about","关于")));
}

function renderGuide() {
  return pageTitle("从第一条记忆开始","Lindy 把个人判断和原始笔记分开保存。你决定哪些内容值得长期保留。") +
    `<div class="guide">
      <h3>开始使用</h3><p>左下角切换到「我的记忆」即可写下第一条内容。也可以继续在示例库中体验。每个库都有独立的来源权限和 Agent 授权。</p>
      <h3>探索星图</h3><p>颜色对应主题。点击星点查看条件、例外和来源，双击聚焦。拖动平移，滚轮或触控板缩放。星图最多显示 160 条正式记忆，更多内容请搜索。图中同主题或共用来源的连线只用于导航。</p>
      <h3>连接笔记</h3><p>选择含有 pages 或 journals 的 Markdown 笔记库。仅目录时，Lindy 只显示页面名称。按需允许阅读或提炼，点击页面查看当前主文，再从原文记录。修改原始笔记后，请到笔记来源重新扫描。失效的判断会退出常规检索。</p>
      <h3>重新核对</h3><p>原文变动后，选择「笔记来源 → 重新扫描」。待核对的记忆会退出普通检索。你可以并排阅读当前主文、修改原有判断并确认。记忆版本会递增，候选仍需单独采纳。含图片、块或展开依赖的证据请通过命令行逐项核对。</p>
      <h3>让 Agent 参与</h3><p>「Agent 连接」会生成只属于当前记忆库的 MCP 配置。默认只能检索正式记忆。需要提交新建议时，额外允许「提交候选」。采纳前可以编辑，也可以直接略过。内容可能被客户端发送给模型，请只授权可信的客户端。</p>
      <h3>编辑、纠正和撤回</h3><p>编辑沿用原记忆的 ID，版本号递增。纠正用于替代有误的判断，产生优先级更高的人工纠正。普通编辑不保留每一版正文。撤回会保留审计记录，从日常检索移除。</p>
      <h3>本机存储</h3><p>应用数据平时保存在${windowsHost ? "%LOCALAPPDATA%\\Lindy Desktop" : "用户资源库的 Application Support / Lindy Desktop"} 内。备份包含敏感信息和已隔离的历史记录，未加密。只在可信设备上管理自己的备份。</p>
    </div>` +
    group("常用快捷键", [["N","新建记忆"],["K","搜索记忆"],["O","切换记忆库"],["1 – 6","切换页面"],
      ["0","星图复位"],["R","刷新页面"],[",","设置"],["↵","在编辑框中保存"]].map(([key,action]) =>
        `<div class="option"><span class="grow">${action}</span><kbd>${shortcut(key)}</kbd></div>`).join(""));
}

function awaitingReview() {
  if (!state.waiting.length) return "";
  return `<section class="review-queue">
    <h3>${icon("clock",16)}${state.waiting.length} 条记忆待核对</h3>
    <p>依据有变化，已暂停检索这些记忆。请先核对当前原文。</p>
    <div class="scroll">${state.waiting.map(item => `<div class="source-row">
      ${dot(item.topic)}<span class="grow cut"><b>${esc(item.title)}</b><small>${esc(item.source || item.topic)}</small></span>
      ${button("compare","核对原文","book","btn",`data-id="${esc(item.id)}"`)}</div>`).join("")}</div>
    </section>`;
}

function compareSource(data) {
  const candidate = data.partition === "candidate";
  const message = data.canRenew ?
    (candidate ? "确认后将更新依据，候选仍需单独采纳。" : "确认后将更新依据并恢复检索。获准检索此库的 Agent 也能读取这条记忆。") :
    data.reason === "complex_evidence" ? "涉及复杂依据或特殊类型，请通过命令行核对。此处只展示可读主文，图片未读，引用未展开。" :
    explain(Error(data.reason));
  const headings = [["适用条件",data.conditions],["例外情况",data.exceptions]].map(([name, entries]) =>
    entries.length ? `<div class="comparison-meta"><b>${name}</b>${entries.map(v => `<p>${esc(v)}</p>`).join("")}</div>` : "").join("");
  const sources = data.sources.map(s => `<section>
      <div class="comparison-heading"><b>${esc(s.page || "对话记录")}</b>
      ${s.changed === true ? chip("已变更","amber") : ""}</div>
      <div class="original-info">${esc(roleName(s.role))} · 当前主文</div>
      <div class="original">${esc(s.body || (s.changed === null ? "无法在此核对" : "原文为空"))}</div>
      ${s.truncated ? '<p class="caption">仅显示前 36,000 字。</p>' : ""}
    </section>`).join("");
  dialog("核对记忆和原文",`${note(data.canRenew ? "shield" : "exception",esc(message),"emphasis")}
    <div class="comparison">
      <section>
        <div class="comparison-heading"><b>${esc(data.title)}</b>${candidate ? chip(data.kind === "ai_inference" ? "AI 推断" : "候选") : ""}</div>
        <div class="original-info">${dot(data.topic)}${esc(data.topic)} · 版本 ${esc(data.revision)}</div>
        <label class="field"><span>${data.canRenew ? "记忆内容 · 可修改" : "原有记忆"}</span>
        <textarea name="content" required rows="7" maxlength="32000" ${data.canRenew ? "" : "readonly"}>${esc(data.content)}</textarea></label>
        ${headings}
      </section><div class="comparison-evidence scroll">${sources || "没有可核对的主文"}</div>
    </div>`, {cls:data.canRenew ? "editor comparison-panel" : "comparison-panel",enter:false,
      ok:data.canRenew ? "确认并更新依据" : "完成",submit:async form => {
        if (!data.canRenew) return;
        const saved = await api("renew",{id:data.id,revision:data.revision,stamp:data.stamp,content:formText(form,"content")});
        closeModal();
        await refresh({id:saved.id,route:saved.status === "candidate" ? "inbox" : "library"});
        toast(saved.status === "candidate" ? "依据已更新，仍需采纳" : "依据已更新，记忆已恢复检索");
      }});
}

function drawSources() {
  const pages = state.sources.pages;
  const count = pages.filter(p => p.scope !== "catalog_only").length;
  const title = pageTitle(activeLibrary().name, `${pages.length} 个目录条目 · ${count} 页允许阅读。原始笔记保持只读。`,
      `<div class="row">${button("scan","重新扫描","refresh")}${button("connect","连接其他笔记库","new","btn primary")}</div>`);
  const page = byId("page");
  if (!pages.length && !activeLibrary().external && state.workspace !== "demo") {
    page.innerHTML = pageTitle("连接笔记库","在独立记忆库中阅读和整理 Markdown 笔记。") +
      `<section class="connect-card">${icon("sources",44)}<h3>把记忆和笔记放在一起看</h3>
        <p>选择包含 pages 或 journals 子目录的文件夹。连接后只建立标题目录，你可以逐页决定是否允许阅读或提炼。</p>
        ${button("connect","选择笔记文件夹","new","btn primary")}</section>` +
      group("权限级别",option("lock","仅目录","保留页面名称，不读取正文。","") +
        option("book","仅阅读","可查看主文，无法将它作为记忆依据。","") +
        option("condition","可提炼","可基于当前原文保存正式记忆，并保留来源。",""));
    return;
  }
  page.innerHTML = title + awaitingReview() + note("shield","仅目录保留名称。仅阅读允许查看主文。可提炼允许将本页作为记忆依据。未授权的引用不会自动展开。") +
    `<div class="source-tools row"><label class="searchbox grow">${icon("search",16)}<input type="search" id="findSource" placeholder="查找页面" aria-label="查找页面" value="${esc(state.sourceQuery)}"></label>
      <select id="sourceFilter" aria-label="权限筛选"><option value="">全部权限</option>${Object.entries(scopeLabels).map(([k,v]) =>
        `<option value="${k}" ${state.sourceFilter === k ? "selected" : ""}>${v}</option>`).join("")}</select>
    </div><div id="sourceChanges"></div><div class="group-body" id="sourceRows"></div><div id="sourceNext"></div>`;
  listSources();
}
let sourcePage = 0;
function showChanges() {
  notifyDraft();
  const count = state.changes.size;
  byId("sourceChanges").innerHTML = count ?
    `<div class="change-bar row"><span class="grow">有 ${count} 项权限变更</span>
      ${button("resetSources","取消更改","","btn flat")}${button("saveSources","核对变更","check","btn primary")}</div>` : "";
  if (byId("query")) byId("query").disabled = count > 0;
}
function listSources() {
  const filter = state.sourceQuery.trim().toLowerCase();
  const pages = state.sources.pages.filter(p => p.page.toLowerCase().includes(filter) &&
                       (!state.sourceFilter || state.sourceFilter === p.scope));
  if (sourcePage * 60 >= pages.length) sourcePage = 0;
  byId("sourceRows").innerHTML = pages.slice(sourcePage*60,(sourcePage+1)*60).map(p => {
    const changed = state.changes.get(p.page);
    const key = changed || p.scope;
    return `<div class="source-row ${changed ? "modified" : ""}">${icon("source",17)}
      <b class="grow cut" title="${esc(p.page)}">${esc(p.page)}</b>
      ${p.scope !== "catalog_only" && !changed ?
        button("openPage","查看原文","book","btn flat",`data-page="${esc(p.page)}"`) : ""}
      <select class="scope-choice" data-page="${esc(p.page)}" aria-label="${esc(p.page)}的权限">
        ${["catalog_only","reference",...(p.scope === "progressive" ? ["progressive"] : []),"core"].map(k =>
        `<option value="${k}" ${key === k ? "selected" : ""}>${scopeLabels[k]}</option>`).join("")}
      </select></div>`;
  }).join("") || '<p class="no-results">没有匹配的页面</p>';
  byId("sourceNext").innerHTML = pages.length > 60 ?
    `<div class="row pager">${button("pagesBack","上一页","left","btn",sourcePage === 0 ? "disabled" : "")}
    第 ${sourcePage+1} / ${Math.ceil(pages.length/60)} 页 ${button("pagesNext","下一页","right","btn",sourcePage+1 >= Math.ceil(pages.length/60) ? "disabled" : "")}</div>` : "";
  showChanges();
}
function changeSources() {
  const changes = [...state.changes].map(([page,scope]) => ({page,scope}));
  const from = new Map(state.sources.pages.map(p => [p.page,p.scope]));
  const warning = changes.some(c => ["core","progressive"].includes(from.get(c.page)) && ["reference","catalog_only"].includes(c.scope));
  dialog("核对页面权限",`${note("shield",warning ?
    "收紧权限会隔离依赖这些来源的记忆。以后再次授权不会自动恢复已隔离的内容。" :
    "保存后将读取新授权的页面并更新索引，不会自动生成记忆。","emphasis")}
    <div class="group-body">${changes.map(c => `<div class="option"><b class="grow cut">${esc(c.page)}</b>
      <span>${scopeLabels[from.get(c.page)]} → ${scopeLabels[c.scope]}</span></div>`).join("")}</div>`,
    {ok:"保存并扫描",submit:async () => {
      const result = await api("permissions",{hash:state.sources.hash,changes});
      state.changes.clear();
      closeModal();
      await refresh();
      toast(result.rescan ? "权限已保存，部分页面需要重新扫描" : "权限与索引已更新",result.rescan);
    }});
}

function renderAgents() {
  const {agents,activity} = state.agents;
  const header = pageTitle("本机 MCP",`授权客户端通过标准输入输出访问「${activeLibrary().name}」。每个连接独立管理。`,
    button("issue","添加连接","new","btn primary"));
  const tabs = `<div class="row tabbar">${[["grants","已授权",agents.length],["events","最近活动",activity.length],["tasks","共享任务",state.tasks.length]]
    .map(([key,name,num]) => button("agentTab",name + (num ? "  " + num : ""),"","tab",`data-key="${key}" aria-pressed="${key === agentTab}"`)).join("")}
    <span class="grow"></span>${glyph("refresh","刷新")}</div>`;
  if (agentTab === "events") {
    return header + tabs + (activity.length ? `<div class="group-body">${activity.map(event =>
      `<div class="option">${icon("activity")}<div class="grow"><b>${esc(toolLabels[event.tool] || event.tool)}</b>
      <p>${esc(event.name)} · ${dateStr(event.time,true)}</p></div>${chip(event.ok ? "完成" : "未完成",event.ok ? "ok" : "amber")}</div>`).join("")}</div>` :
      emptyState("activity","暂无调用","这里显示最近 100 次工具调用的时间、工具和执行状态，不记录参数或结果。"));
  }
  if (agentTab === "tasks") {
    if (state.taskError) return header + tabs + note("exception",esc(state.taskError),"emphasis");
    return header + tabs + (state.tasks.length ? `<div class="group-body">${state.tasks.map(t =>
      `<div class="option">${icon("inbox")}<div class="grow"><b>${esc(t.goal || "受来源权限保护的任务")}</b>
        ${t.next_step ? `<p>下一步 · ${esc(t.next_step)}</p>` : ""}
        <p>${esc(t.updated_by)} · ${dateStr(t.updated_at,true)} · 版本 ${esc(t.revision)}</p></div>
        ${chip(t.status === "in_progress" ? "进行中" : t.status)}</div>`).join("")}</div>` :
        emptyState("inbox","还没有共享任务","开启共享任务后，同一记忆库中获准的 Agent 可以交接目标和下一步。"));
  }
  const list = agents.length ? `<div class="group-body">${agents.map(grant =>
    `<div class="option agent-row"><span class="box-icon">${icon("terminal")}</span>
      <div class="grow"><b>${esc(grant.name)}</b><p>${grant.lastUsed ? "上次调用 " + dateStr(grant.lastUsed,true) : "尚无调用 · 创建于 " + dateStr(grant.created,true)}</p>
      <div class="tags">${grant.scopes.map(scope => chip(grantLabels[scope])).join("")}</div></div>
      ${button("revoke","撤销授权","","btn",`data-key="${esc(grant.id)}"`)}</div>`).join("")}</div>` :
    `<div class="connect-card">${icon("agents",44)}<h3>把记忆带到你使用的 Agent</h3>
      <p>只读连接可以搜索和核对正式记忆。你还可以允许 Agent 查看关联原文、提交候选，或交接任务。</p>
      ${button("issue","创建第一个连接","new","btn primary")}</div>`;
  return header + tabs + (!state.connected ? note("exception","笔记目录已离线，Agent 访问已暂停。你仍可以撤销连接。","emphasis") : "") + list + group("接入步骤",
    option("local","先将 Lindy 移入「应用程序」","配置使用当前应用路径。移动后，请撤销旧授权并重新创建连接。","") +
    option("copy","选择配置格式","通用 JSON 或 Codex TOML。Lindy 会先启动本机 MCP 进程检查工具权限，再把配置复制到剪贴板。","") +
    option("shield","只交给可信的客户端","客户端可以把结果发送给模型。撤销后会拒绝新请求，已送达的副本无法收回。",""));
}

function newGrant() {
  const permissions = [
    ["read","检索、查看正式记忆和关联条目。"],
    ["evidence","查看当前记忆所关联页面的主文，包括该页其他段落。"],
    ["propose","可提交待确认建议。只有你能采纳、纠正或撤回。"],
    ["tasks","可读写本库共享的任务目标与下一步，包括其他已授权 Agent 的任务。"]
  ];
  dialog("添加 Agent 连接",`<div class="form-row">${input("name","连接名称","",64,"例如 我的写作助手","autofocus")}
    <label class="field"><span>配置格式</span><select name="format">
    <option value="json">通用 JSON</option><option value="toml">Codex TOML</option></select></label></div>
    <div class="permissions">${permissions.map(([scope,info]) => `<label class="permission">
      <input type="checkbox" name="scopes" value="${scope}" ${scope === "read" ? "checked disabled" : ""}>
      <span><b>${grantLabels[scope]}</b><p>${info}</p></span></label>`).join("")}</div>
    ${note("shield",`仅授权「${esc(activeLibrary().name)}」。配置含访问密钥，将复制到系统剪贴板。客户端可能把结果发给模型。`,"emphasis")}`,
    {ok:"创建并复制配置", enter:false, submit:async form => {
      const format = form.get("format");
      const grant = await api("issue",{name:formText(form,"name"),format,scopes:["read",...form.getAll("scopes")]});
      agentTab = "grants";
      if (state.route === "agents") render();
      const how = format === "toml" ?
        "请在 60 秒内粘贴到 Codex 的个人 config.toml 末尾。配置含密钥，请勿写入共享项目。" :
        "请在 60 秒内粘贴到可信客户端的本机 MCP 配置中。已有 mcpServers 时只合并新条目。";
      dialog("MCP 配置已复制",`
         ${note("condition",esc(grant.name) + " · 本机已核验 " + Number(grant.toolCount) + " 项工具")}
         <div class="guide"><p>${how}重新加载客户端后，试试让它搜索一条记忆。可到「最近活动」核对调用。</p>
         <p>访问密钥仅生成一次。剪贴板内容未变化时，Lindy 会在 60 秒后或退出时清除它。剪贴板历史工具可能留有副本。</p></div>`,
         {ok:"完成",enter:false,submit:async()=>{}});
    }});
}

function revokeGrant(id) {
  const entry = state.agents.agents.find(a => a.id === id);
  if (!entry) return;
  dialog("撤销连接授权？",`<p>「${esc(entry.name)}」将无法继续访问此库。已发出的数据无法收回，正在写入的操作仍可能完成。请同时在客户端删除旧配置。</p>`,
    {ok:"撤销授权",danger:true,enter:false,submit:async () => {
      await api("revoke",{id});
      closeModal();
      render();
      toast("授权已撤销");
    }});
}

function exportDialog() {
  dialog("导出本机备份",`${note("shield","ZIP 备份未加密，请只保存在可信的私人目录。","emphasis")}
    <p>「${esc(activeLibrary().name)}」的记忆、任务、图谱路径、权限和已隔离的历史记录会一同保存。</p>
    <p>不含原始笔记、图片附件、模型和 Agent 密钥。若使用外部笔记库，请单独备份原文件。</p>`,
    {ok:"选择保存位置…",enter:false,submit:async () => {
      await api("export");
      closeModal();
      toast("备份已导出并通过校验");
    }});
}
async function verifyDialog() {
  const data = await api("verify");
  dialog("备份校验通过",`${note("condition","已在临时目录完成试恢复，当前记忆库保持不变。")}
    <p>创建时间 · ${dateStr(data.created,true)}<br>数据库格式 · v${Number(data.schema)}<br>归档条目 · ${Number(data.files)}</p>
    <p class="caption">校验确认格式与内容完整性。请只恢复可信备份。</p>`);
}
function restoreDialog() {
  dialog("恢复到新记忆库",`${input("name","新库名称","恢复的记忆",60,"","autofocus")}
    <label class="field"><span>备份原来的来源</span>
      <select name="origin">
        <option value="personal">纯手记 · 无原文依据</option>
        <option value="external">外部笔记库 · 选择原文件夹</option>
        <option value="demo">Lindy 示例库 · 重建虚构原文</option>
      </select>
    </label>
    ${note("shield","只使用自己创建或信任的备份。外部笔记库将按备份中的授权读取页面以核对身份。原库、原文件和当前连接保持不变。","emphasis")}`,
    {ok:"选择备份…",enter:false,submit:async form => {
      const origin = form.get("origin");
      const data = await api("restore",{name:formText(form,"name"),sample:origin === "demo",external:origin === "external"});
      closeModal();
      snapshot(data);
      nav("atlas");
      toast("已恢复到新记忆库");
    }});
}

async function renderPage(run) {
  byId("view").innerHTML = '<div id="pageScroll" class="scroll"><div id="page" class="page"></div></div>';
  const el = byId("page");
  if (state.route === "settings") el.innerHTML = renderSettings();
  if (state.route === "help") el.innerHTML = renderGuide();
  if (state.route === "sources") {
    if (!state.connected) {
      el.innerHTML = pageTitle("笔记目录不可用","无法确认当前目录与原授权目录一致，已暂停磁盘读取和 Agent 访问。") +
        note("shield","请连接原来的磁盘。如果目录已移动，重新选择原始笔记库。Lindy 将依据已授权的页面核对身份。","emphasis") +
        group("恢复访问",option("refresh","重新检查","磁盘重新连接后可以直接检查。",button("refresh","重新检查")) +
          (activeLibrary().external ? option("sources","定位原笔记库","只有目录标题、没有足够正文依据时，无法自动核对身份。",button("reconnect","选择目录…")) : "") +
          option("agents","管理连接","可以查看或撤销现有连接。",button("agents","管理")));
      return;
    }
    el.innerHTML = pulse();
    const [data, waiting] = await Promise.all([api("sources"),api("waiting")]);
    if (serial !== run) return;
    state.sources = data;
    state.waiting = waiting.items;
    sourcePage = 0;
    drawSources();
  }
  if (state.route === "agents") {
    el.innerHTML = pulse();
    const [data, taskData] = await Promise.all([api("agents"),
      api("tasks").catch(error => ({tasks:[],error:explain(error)}))]);
    if (serial !== run) return;
    state.agents = data;
    state.tasks = taskData.tasks;
    state.taskError = taskData.error;
    el.innerHTML = renderAgents();
  }
}
async function setPref(change) {
  state.prefs = await api("preferences",change);
  applyPreferences();
  const y = byId("pageScroll")?.scrollTop;
  render();
  if (y && byId("pageScroll")) byId("pageScroll").scrollTop = y;
}

async function pageAction(name, el) {
  switch (name) {
    case "theme": await setPref({theme:el.dataset.key}); break;
    case "compare": {
      if (state.changes.size) { toast("请先确认或取消权限变更。",true); break; }
      const run = serial;
      const data = await api("compare",{id:el.dataset.id});
      if (run === serial && !modal.open) compareSource(data);
      break;
    }
    case "reconnect":
      snapshot(await api("reconnect"));
      render();
      toast("已核对并重新连接原笔记库");
      break;
    case "openPage": {
      const page = el.dataset.page, run = serial;
      const data = await api("readPage",{page});
      if (run === serial) original(data, ["core","progressive"].includes(state.sources.pages.find(p => p.page === page)?.scope));
      break;
    }
    case "scan": {
      if (state.changes.size) { toast("请先确认或取消权限变更。",true); break; }
      el.disabled = true;
      el.innerHTML = pulse() + " 正在扫描";
      try {
        const result = await api("scan");
        await refresh();
        toast(result.complete ? "笔记索引已更新" : "部分来源未能读取，请检查目录和权限。",!result.complete);
      } finally { el.disabled = false; el.innerHTML = icon("refresh",16) + "重新扫描"; }
      break;
    }
    case "pagesBack": case "pagesNext":
      sourcePage += name === "pagesNext" ? 1 : -1;
      listSources();
      byId("pageScroll").scrollTop = 0;
      break;
    case "resetSources": state.changes.clear(); listSources(); break;
    case "saveSources": changeSources(); break;
    case "agentTab":
      agentTab = el.dataset.key;
      byId("page").innerHTML = renderAgents();
      break;
    case "issue": newGrant(); break;
    case "revoke": revokeGrant(el.dataset.key); break;
    case "backup": exportDialog(); break;
    case "verify": await verifyDialog(); break;
    case "restore": restoreDialog(); break;
    default: return false;
  }
  return true;
}

document.addEventListener("input", e => {
  if (e.target.id === "findSource") { state.sourceQuery = e.target.value; sourcePage = 0; listSources(); }
});
document.addEventListener("change", e => {
  const target = e.target;
  if (target.dataset.pref) setPref({[target.dataset.pref]:target.checked}).catch(report);
  if (target.id === "sourceFilter") { state.sourceFilter = target.value; sourcePage = 0; listSources(); }
  if (target.classList.contains("scope-choice")) {
    const name = target.dataset.page, original = state.sources.pages.find(entry => entry.page === name);
    if (original.scope === target.value) state.changes.delete(name);
    else state.changes.set(name, target.value);
    listSources();
    [...document.querySelectorAll(".scope-choice")].find(el => el.dataset.page === name)?.focus({preventScroll:true});
  }
});
