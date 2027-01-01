"use strict";
const windowsHost = !!window.lindyWindows;
const shortcut = key => (windowsHost ? "Ctrl+" : "⌘") + key;
if (windowsHost) document.documentElement.classList.add("windows");
const sections = {atlas:"记忆星图", library:"全部记忆", inbox:"待确认", timeline:"时间线",
                  sources:"笔记来源", agents:"Agent 连接", settings:"设置", help:"使用指南", search:"搜索结果"};
const kinds = {experience:"经验", user_principle:"个人原则", case:"案例", historical_view:"历史观点",
               external_reference:"外部参考", manual_correction:"人工纠正", candidate:"候选", ai_inference:"AI 推断"};
const roles = {primary:"主要依据", supporting:"补充依据", condition:"条件", exception:"例外", case:"案例",
               embedded:"嵌入", referenced:"引用"};
const roleName = (key, fallback = "依据") => Object.hasOwn(roles, key) ? roles[key] : fallback;
const scopeLabels = {core:"可提炼", progressive:"渐进提炼", reference:"仅阅读", catalog_only:"仅目录"};
const toolLabels = {memory_search:"搜索记忆", memory_get:"查看记忆", memory_propose:"提交候选",
                    memory_related:"关联记忆", memory_evidence:"查看原文", task_checkpoint:"保存任务", task_resume:"接续任务"};
const grantLabels = {read:"检索正式记忆", propose:"提交候选", evidence:"查看关联原文", tasks:"共享任务"};
const byId = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const short = (s, n) => Array.from(s || "").length > n ? Array.from(s).slice(0, n).join("") + "…" : s;
const dayOnly = value => /^\d{4}-\d{2}-\d{2}$/.test(value);
const localDate = value => new Date(dayOnly(value) ? value + "T00:00:00" : value);
const dateFormats = [false,true].map(time => new Intl.DateTimeFormat("zh-CN", {
  year:"numeric", month:"short", day:"numeric", ...(time && {hour:"2-digit",minute:"2-digit",hour12:false})
}));
const dateStr = (value, time = false) => {
  const d = localDate(value);
  if (isNaN(d.getTime())) return "时间未知";
  return dateFormats[time && !dayOnly(value) ? 1 : 0].format(d);
};
const button = (action, label, ic = "", style = "btn", more = "") =>
  `<button type="button" data-action="${action}" class="${style}" ${more}>${ic ? icon(ic, 16) : ""}${esc(label)}</button>`;
const glyph = (action, label, ic = action, attr = "") =>
  `<button type="button" class="glyph" aria-label="${esc(label)}" title="${esc(label)}" data-action="${action}" ${attr}>${icon(ic)}</button>`;
const chip = (text, cls = "") => `<span class="chip ${cls}">${esc(text)}</span>`;
const dot = topic => `<span class="dot" style="--color:${color(topic)}"></span>`;
const pulse = () => '<span class="spinner"></span>';
const rule = '<div class="line"></div>';
const pageSet = a => new Set([a.source, ...(a.also || [])].filter(Boolean));
function relation(a, b) {
  if (a.id === b.id) return "";
  const pages = pageSet(a);
  if ([...pageSet(b)].some(p => pages.has(p))) return "共同来源";
  return a.topic === b.topic ? "相同主题" : "";
}
function emptyState(ic, title, copy, controls = "") {
  return `<div class="empty">${icon(ic, 35)}<strong>${esc(title)}</strong><p>${esc(copy)}</p><div class="row">${controls}</div></div>`;
}
function typeOptions(all = false, selected = "") {
  const keys = all ? Object.keys(kinds).filter(k => k !== "candidate") :
               ["experience", "user_principle", "case", "historical_view", "external_reference"];
  return (all ? '<option value="">全部类型</option>' : "") + keys.map(k =>
    `<option value="${k}" ${selected === k ? "selected" : ""}>${kinds[k]}</option>`).join("");
}

function renderSidebar() {
  const counts = new Map([...state.topics].sort((a,b) => topicColors.get(a.name) - topicColors.get(b.name))
    .map(entry => [entry.name,entry.count]));
  const pending = state.pending, lib = activeLibrary();
  const nav = key => `<button type="button" data-action="nav" data-route="${key}" class="nav-btn"
      ${key === state.route && !state.topic ? 'aria-current="page"' : ""} title="${sections[key]}">
      ${icon(key, 18)}<span>${sections[key]}</span>${key === "inbox" && pending ? `<span class="badge">${pending}</span>` : ""}
    </button>`;
  byId("sidebar").innerHTML = `<div class="brand">${brand(34)}<strong>Lindy</strong>${glyph("sidebar","收起侧边栏","sidebar")}</div>
    <nav>${["atlas","library","inbox","timeline"].map(nav).join("")}</nav>
    <section class="topics">
      <button class="group-title" data-action="topics" aria-expanded="${state.topicsOpen}">主题 <span>${icon(state.topicsOpen ? "down" : "right", 13)}</span></button>
      <div id="topics" class="scroll" ${state.topicsOpen ? "" : "hidden"}>${[...counts].map(([name, count]) =>
        `<button class="nav-btn topic-btn" data-action="topic" data-topic="${esc(name)}" ${state.topic === name ? 'aria-current="page"' : ""}
           title="${esc(name)}">${dot(name)}<span class="cut">${esc(name)}</span><span class="amount">${count}</span></button>`
      ).join("") || '<p class="caption">创建记忆后，主题会显示在这里。</p>'}</div>
    </section>
    <nav class="system">${["sources","agents","settings"].map(nav).join("")}</nav>
    <div class="workspace-chooser">
      <button data-action="workspaces" class="workspace-button" title="切换记忆库 ${shortcut("O")}">
        <span class="box-icon">${icon("layers",18)}</span>
        <span class="workspace-text"><strong class="cut">${esc(lib.name)}</strong>
        <small>${!state.connected ? "来源离线 · Agent 已暂停" : state.workspace === "demo" ? "示例记忆库" : lib.external ? "本地笔记库" : "本机存储"}</small></span>
        ${icon("chevrons",14)}
      </button>
    </div>`;
}

function renderToolbar() {
  const searching = state.route === "search";
  const total = state.route === "inbox" ? state.pending : state.total - state.pending;
  byId("toolbar").innerHTML = `<div class="breadcrumb">
    ${!state.sidebar ? glyph("sidebar","展开侧边栏","sidebar") : ""}
    ${searching ? glyph("exitSearch","返回","back") : ""}
    <h1>${esc(sections[state.route])}</h1>
    ${state.topic ? `<span class="divider">/</span><button data-action="clearTopic" class="current-topic cut">${dot(state.topic)} <span class="cut">${esc(state.topic)}</span> ${icon("x",13)}</button>` :
       usesInspector() && !searching ? `<span class="total">${total} 条</span>` : ""}
    </div>
    <div class="row actions">
      <label class="searchbox">${icon("search",16)}<input id="query" type="search" value="${esc(state.query)}" placeholder="搜索记忆" autocomplete="off" spellcheck="false" maxlength="512" aria-label="搜索记忆">
        ${state.query ? glyph("exitSearch","清空搜索","x") : '<kbd>' + shortcut("K") + '</kbd>'}
      </label>
      ${!state.connected ? button("sources","来源离线","exception","btn") :
        button("new","新建记忆","new","btn primary",'title="新建记忆 ' + shortcut("N") + '"')}
      ${usesInspector() ? glyph("inspector",state.inspector ? "隐藏详情" : "显示详情","panel",`aria-pressed="${state.inspector}"`) : glyph("help","使用指南","help")}
    </div>`;
}

function atlasView(items) {
  const cap = 160;
  const chosen = items.find(item => item.id === state.id);
  const shown = items.slice(0, cap);
  if (chosen && !shown.includes(chosen)) shown[shown.length - 1] = chosen;
  byId("view").innerHTML = `<section id="sky" aria-label="交互记忆星图">
    <canvas tabindex="0" role="group" aria-label="使用方向键切换记忆"></canvas>
    <div class="pulse" hidden><i></i></div>
    <div class="sky-tip" hidden><b></b><p></p></div>
    <div class="sky-status">
      ${state.workspace === "demo" ? `<button class="sample-label" data-action="workspaces">${icon("sparkle",13)}示例库 · 切换到我的记忆${icon("right",12)}</button>` : ""}
      ${items.length > cap ? button("library",`星图显示 ${cap} 条 · 查看列表`,"","sample-label") : ""}
    </div>
    <div class="map-bottom">
      <div class="tools">${glyph("minus","缩小","minus")}<button type="button" data-action="fit" id="scale" title="重置缩放">100%</button>${glyph("plus","放大","new")}
        <i></i>${glyph("fit","适应视图 " + shortcut("0"),"fit")}</div>
      <div class="tools">${glyph("focus","聚焦选中记忆","focus")}${glyph("labels","显示标签","labels",`aria-pressed="${state.labels}"`)}<i></i>${glyph("mapHelp","星图操作与连线说明","help")}</div>
    </div></section>`;
  atlas = new SkyAtlas(byId("sky"), {
    items: shown, color, selected: state.id, labels: state.labels, light: lightMode(), reduced: reducedMotion(),
    select: id => choose(id, true), scale: n => { if (byId("scale")) byId("scale").textContent = n + "%"; }
  });
  atlas.choose(state.id);
}

function memoryRow(item, event = "") {
  return `<button type="button" class="memory-row" data-action="select" data-id="${esc(item.id)}" aria-current="${item.id === state.id}" style="--color:${color(item.topic)}">
    <div class="row row-top">${dot(item.topic)}<span class="type-name cut">${esc(item.topic)}</span>
      <span class="quiet">·</span>${esc(kinds[item.kind] || item.kind)}
      ${item.status === "candidate" && state.route !== "inbox" ? chip("待确认","amber") : ""}
      <span class="grow"></span><span class="row-date">${event ? esc(event) : dateStr(item.updated)}</span>
    </div>
    <strong>${esc(item.title)}</strong><p>${esc(item.preview)}</p>
    <div class="row row-bottom">${item.source ? icon("source",13) : icon("edit",13)}
      <span class="cut">${esc(item.source || item.author)}</span>
      ${item.conditionsCount ? `<span>· &nbsp;${item.conditionsCount} 个条件</span>` : ""}
      ${item.exceptionsCount ? `<span>· &nbsp;${item.exceptionsCount} 个例外</span>` : ""}
      ${item.revision > 1 ? `<span class="push">修订 ${esc(item.revision)}</span>` : ""}
    </div>
  </button>`;
}

function listView(items, page = null) {
  const timeline = state.route === "timeline", inbox = state.route === "inbox";
  const dates = timeline ? items.flatMap(item => {
    const events = [{date:item.created, item, type:item.kind === "manual_correction" ? "人工纠正" : "创建"}];
    if (item.updated !== item.created && item.revision > 1) events.push({date:item.updated, item, type:"最近修改"});
    return events;
  }).sort((a,b) => localDate(b.date) - localDate(a.date)) : [];
  const length = timeline ? dates.length : items.length;
  const pages = Math.max(1, Math.ceil(length / PAGE_SIZE));
  const idAt = index => timeline ? dates[index]?.item.id : items[index]?.id;
  if (page !== null) state.listPage = page;
  else if (state.id) {
    const displayed = state.listPage * PAGE_SIZE;
    const present = timeline ? dates.slice(displayed,displayed + PAGE_SIZE).some(e => e.item.id === state.id) :
                               items.slice(displayed,displayed + PAGE_SIZE).some(i => i.id === state.id);
    if (!present) {
      const hit = timeline ? dates.findIndex(e => e.item.id === state.id) : items.findIndex(i => i.id === state.id);
      state.listPage = Math.max(0, Math.floor(hit / PAGE_SIZE));
    }
  }
  state.listPage = Math.min(Math.max(0,state.listPage),pages - 1);
  const offset = state.listPage * PAGE_SIZE;
  const pager = pages <= 1 ? "" : `<div class="row pager list-pager">
    ${button("prevList","上一页","left","btn",state.listPage === 0 ? "disabled" : "")}
    <label>第 <input id="listPage" type="number" min="1" max="${pages}" value="${state.listPage+1}" aria-label="转到页码"> / ${pages} 页</label>
    ${button("nextList","下一页","right","btn",state.listPage === pages - 1 ? "disabled" : "")}</div>`;
  let list = "";
  if (timeline) {
    let day = "";
    list = dates.slice(offset,offset + PAGE_SIZE).map(({item,date,type}) => {
      const display = dateStr(date);
      const heading = day !== display ? `<h3>${icon("calendar",14)}${display}</h3>` : "";
      day = display;
      const time = dayOnly(date) ? "" : " · " + localDate(date).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit",hour12:false});
      return heading + memoryRow(item, type + time);
    }).join("");
  } else list = items.slice(offset,offset + PAGE_SIZE).map(item => memoryRow(item)).join("");
  const head = inbox ? `<div class="note">${icon("inbox")}<span>采纳前，候选只在这里和桌面搜索中可见。Agent 不能将它们当作正式记忆检索。</span></div>` :
      timeline ? '<div class="timeline-note">按创建与最近修改时间排列，内容显示当前版本。</div>' :
      `<div class="list-controls"><div class="row">${icon("filter",16)}
          <select id="kindFilter" aria-label="筛选类型">${typeOptions(true, state.kind)}</select></div>
        <span class="caption grow">${items.length} 条${state.route === "search" && state.searchMore ?
          " · 请细化关键词" : state.loadingPages ? " · 载入中" : ""}</span>
        <div class="row">${icon("sort",16)}<select id="sort" aria-label="排序">
          ${state.route === "search" ? '<option value="relevance">相关性</option>' : ""}
          <option value="updated">最近更新</option><option value="created">最早创建</option><option value="title">标题顺序</option>
        </select></div></div>`;
  byId("view").innerHTML = `<div class="collection ${timeline ? "timeline" : ""}">${head}
    <div id="rows" class="scroll">${list || (inbox ?
       emptyState("condition","确认完毕","Agent 提交的新建议会出现在这里。",button("agents","管理连接","agents")) :
       state.kind ? emptyState("filter","没有符合条件的记忆","尝试其他类型。",button("resetFilter","清除筛选")) :
       state.route === "search" ? emptyState("search","没有找到相关记忆","换一个关键词，或清除搜索查看全部。",button("exitSearch","清除搜索")) :
       emptyLibrary())}</div>${pager}</div>`;
  if (byId("sort")) byId("sort").value = state.sort;
  return idAt(offset);
}

function emptyLibrary() {
  return emptyState("sparkle","从一条记忆开始","写下值得保留的经验，或从已授权的 Markdown 页面提炼。主题和来源会把记忆连成星图。",
    button("new","新建记忆","new","btn primary") + button("sources","笔记来源","sources"));
}

function relatedView(item) {
  const linked = state.items.filter(i => i.status === "active" && relation(i, item))
    .sort((a,b) => Number(a.topic !== item.topic) - Number(b.topic !== item.topic)).slice(0, 8);
  if (!linked.length) return "";
  return `<section class="inspector-block"><h3>关联记忆</h3>
    <div class="related">${linked.map(i => `<button type="button" data-action="related" data-id="${esc(i.id)}" title="${esc(relation(i,item) + ' · ' + i.title)}">
      ${dot(i.topic)}<span class="cut">${esc(i.title)}</span>${icon("open",14)}</button>`).join("")}</div>
  </section>`;
}

function renderInspector() {
  const el = byId("inspector"), item = state.detail;
  el.hidden = !usesInspector() || !state.inspector || !state.id;
  if (el.hidden) { el.replaceChildren(); return; }
  const head = `<div class="inspector-head"><span>记忆详情</span><span class="grow"></span>
    ${item ? glyph("memoryMenu","更多操作","more") : ""}${glyph("inspector","隐藏详情","x")}</div>`;
  if (!item || item.id !== state.id) { el.innerHTML = head + '<div class="empty">' + pulse() + '</div>'; return; }
  const pending = item.status === "candidate";
  const conditions = item.conditions.length || item.exceptions.length ?
    `<div class="criteria">
      ${[["conditions","适用条件","condition"],["exceptions","例外情况","exception"]].map(([key,label,ic]) =>
        item[key].length ? `<div class="criterion ${ic}">${icon(ic,16)}<div><b>${label}</b>
         ${item[key].map(v => `<p>${esc(v)}</p>`).join("")}</div></div>` : "").join("")}
    </div>` : "";
  const source = item.sources.length ? item.sources.map((s,index) =>
    `<button class="source-card" type="button" data-action="evidence" data-index="${index}">
      ${icon("source",17)}<span><b class="cut">${esc(s.page)}</b>
      ${item.sources.length > 1 ? `<small>${esc(roleName(s.role))}</small>` : ""}</span>${icon("open",15)}
    </button>`).join("") :
    `<div class="source-line">${icon("edit",15)}${esc(item.author === "我" ? "手动记录" : item.author)}${item.basis === "dialogue_user_approved" ? " · 已采纳" : ""}</div>`;
  const previous = item.previous ? `<details class="previous"><summary>被纠正的判断</summary><b>${esc(item.previous.title)}</b><p>${esc(item.previous.content)}</p></details>` : "";
  const edit = button("edit","编辑","edit","btn grow");
  const ctl = pending ?
    button("reject","略过","","btn") + button("approve","采纳为记忆","check","btn primary grow") :
    edit + (item.kind !== "manual_correction" && item.canCorrect ? button("correct","纠正","correct","btn grow") : "");
  el.innerHTML = `${head}
    <article class="inspector-content scroll" style="--color:${color(item.topic)}">
      <div class="tags">${dot(item.topic)}<button class="cut" data-action="topic" data-topic="${esc(item.topic)}">${esc(item.topic)}</button>
       <span>·</span><small>${esc(kinds[item.kind] || item.kind)}</small>${pending ? chip("待确认","amber") : ""}</div>
      <h2>${esc(item.title)}</h2>
      <div class="paragraph">${esc(item.content)}</div>
      ${conditions}${previous}
      <section class="inspector-block"><h3>记忆来源</h3>${source}
      ${item.hasImages ? '<p class="caption">含图像证据，桌面端未读取图片。</p>' : ""}</section>
      ${relatedView(item)}
      <div class="metadata">${icon("clock",14)}<span title="${esc(dateStr(item.created,true) + ' · ' + item.author)}">${dateStr(item.updated)} · 版本 ${esc(item.revision)}</span></div>
    </article>
    <div class="inspector-foot row">${ctl}</div>`;
}
