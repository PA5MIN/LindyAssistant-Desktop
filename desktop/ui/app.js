"use strict";

const state = {
  workspace:"", libraries:[], items:[], detail:null, id:"", scope:"", connected:true, version:"",
  route:"atlas", topic:"", query:"", matches:null, more:false, kind:"", sort:"updated",
  inspector:true, sidebar:true, topicsOpen:true, labels:true, prefs:{theme:"dark"}, ready:false,
  sources:null, changes:new Map(), agents:null, tasks:[], sourceQuery:"", sourceFilter:"",
  pending:0, total:0, topics:[], snapshotId:"", listPage:0, loadingPages:false, searchMore:false,
  agentVersion:"", active:true, waiting:[]
};
const palette = {
  dark:["#ffca7b","#70d5ba","#a5a2ff","#f39181","#7cbff8","#d99bef","#b2d77e","#f3a4c7"],
  light:["#a45d0d","#19836e","#6657bc","#b54b3f","#2a6ea7","#9a43a7","#548918","#ae4172"]
};
const darkQuery = matchMedia("(prefers-color-scheme: dark)");
const motionQuery = matchMedia("(prefers-reduced-motion: reduce)");
const lightMode = () => state.prefs.theme === "light" || state.prefs.theme === "system" && !darkQuery.matches;
const reducedMotion = () => !!state.prefs.reduceMotion || motionQuery.matches;
const activeLibrary = () => state.libraries.find(lib => lib.key === state.workspace) || {name:"Lindy"};
const usesInspector = () => ["atlas","library","inbox","timeline","search"].includes(state.route);
let atlas, serial = 0, searchID = 0, searchTimer, chosenID = 0, toastTimer, beforeSearch = "atlas";
let topicColors = new Map(), pageSerial = 0, activationID = 0;
const PAGE_SIZE = 60;

function color(topic) {
  const colors = lightMode() ? palette.light : palette.dark;
  return colors[(topicColors.get(topic) || 0) % colors.length];
}
function applyPreferences() {
  document.documentElement.dataset.theme = lightMode() ? "light" : "dark";
  document.documentElement.classList.toggle("reduce", reducedMotion());
}
const errors = {
  revision_conflict:"这条记忆已被其他操作更新。请重新打开后再修改。",
  supersede_target_unavailable:"原判断已不可用，请刷新后重试。",
  knowledge_not_accessible:"记忆已撤回、失效或访问权限已变化。请刷新记忆库。",
  rules_conflict:"授权已在别处发生变化。请刷新后重新选择。",
  rules_unreadable:"权限文件无法读取。请检查本机数据或从可信备份恢复。",
  rules_missing_unexpectedly:"权限文件缺失，已暂停访问。请恢复权限或使用可信备份。",
  unknown_workspace:"找不到这个记忆库。",
  selection_unreadable:"无法读取上次选中的库。请选择记忆库，重新保存选择。",
  library_metadata_missing:"这个库缺少识别文件，已停止初始化以保护旧授权。请选择其他库或从备份恢复。",
  invalid_grant:"请检查连接名称和权限。名称不能包含凭据、换行或其他控制字符。",
  mcp_check_failed:"本机 MCP 启动或工具核验失败，此次授权已撤销。请检查应用完整性和笔记库状态。",
  clipboard_failed:"无法写入剪贴板，此次授权已撤销。请稍后重试。",
  revoke_required:"配置生成失败。请关闭对话框，刷新连接列表并撤销此次授权。",
  invalid_exclusions:"排除关键词最多 256 个，每条不超过 256 字。",
  source_too_large:"当前页面太长，无法完整核对。请在笔记应用中阅读并通过 CLI 更新。",
  items_changed:"记忆库已更新，请刷新查看最新内容。",
  rules_changed_during_browse:"浏览期间权限发生变化，请刷新。",
  scan_rules_changed:"扫描期间权限有变化，已取消本次扫描。请重新扫描。",
  catalog_busy:"索引正在更新，请稍后再试。",
  previously_withdrawn_do_not_auto_recreate:"该记忆已撤回。请核对后再记录新的判断。",
  previously_superseded_do_not_auto_recreate:"该判断已被纠正。请查找最新的人工纠正。",
  invalid_graph:"请选择包含 pages 或 journals 子目录的笔记库。",
  graph_identity_mismatch:"原目录无法通过内容核验。请检查所选笔记库。只有目录、没有正文授权的备份可以尝试按纯手记恢复。",
  original_graph_required:"这份备份依赖笔记。请选择示例库或原笔记库进行恢复。",
  single_graph_required:"桌面版只恢复单一图谱的备份。多图谱请使用 CLI 恢复。",
  graph_binding_unverified:"笔记库身份尚未通过核验。请选择其他记忆库或从可信备份恢复。",
  graph_unavailable:"无法访问原笔记库。请重新连接磁盘并确认目录仍在原处。",
  source_unavailable:"这页原文不可访问，请检查页面和授权。",
  source_changed:"原文已改变。请重新扫描并核对页面，之后再保存。",
  invalid_source_fingerprint:"来源指纹已变化。请重新扫描并核对原文。",
  primary_only_blocked_by_restricted_dep:"这页依赖未授权的来源，暂时无法提炼。",
  dep_revoked_by_rules:"相关来源的权限已撤销。",
  source_revoked_by_rules:"该来源不再允许提炼。",
  dialogue_contains_secret_like_content:"检测到疑似密钥或凭据。请删除敏感内容后再保存。",
  protected_by_manual_correction:"此判断已有人工纠正，请直接编辑纠正后的记忆。",
  source_fingerprint_mismatch:"来源版本不匹配，请重新扫描原文。",
  invalid_text:"文本太长或格式不正确，请检查输入。",
  invalid_list:"条件与例外分别最多 24 条，每条不超过 640 字。",
  required:"请填写所有必填项。",
  invalid_archive:"备份未通过完整性校验，请选择有效的 Lindy 备份。",
  archive_too_large:"解压内容超过 512 MiB，请使用 CLI 校验并恢复。",
  unsafe_destination:"请将备份保存在笔记库、应用数据和代码仓库以外的私人目录。",
  workspace_changed:"存储实例与记忆库不匹配，已停止读取。",
  state_schema_incompatible:"数据库版本不兼容，已停止读取。请备份后使用匹配的运行时迁移。",
  access_denied:"系统拒绝访问所选文件。请检查文件权限。",
  not_found:"找不到文件，请检查是否被移动。",
  database_error:"数据库不可用，请检查磁盘空间及记忆库状态。",
  busy:"另一项操作尚未完成，请稍后再试。",
  frame_limit:"本次请求或结果过大，请缩小范围后重试。",
  engine_interrupted:"本地引擎连接中断。请刷新并核对保存状态后再操作。",
  invalid_request:"本次操作无法完成，请检查输入和记忆库状态。",
  complex_evidence:"此记忆涉及图片、块或展开依赖，请通过 CLI 纠正。",
  candidate_only:"请先采纳这条候选。",
  source_stale:"来源已过期，请重新扫描后核对。",
  invalid_agent_name:"请使用 1 至 64 个可显示字符。"
};
function explain(error) {
  const key = error?.message || "";
  return errors[key] || (/^[a-z][a-z0-9_]+$/.test(key) ? `操作未完成（${key}）` : "操作未完成，请刷新后重试。");
}
function toast(message, isError = false) {
  const el = byId("toasts");
  clearTimeout(toastTimer);
  el.innerHTML = `<div class="toast ${isError ? "warn" : ""}">${icon(isError ? "exception" : "condition",17)}<span>${esc(message)}</span></div>`;
  toastTimer = setTimeout(() => el.replaceChildren(), isError ? 5300 : 2750);
}
function report(error) {
  if (error?.message === "cancelled") return;
  const box = byId("formError");
  if (byId("modal").open && box) {
    box.hidden = false;
    box.textContent = explain(error);
  } else toast(explain(error), true);
}
async function api(action, args = {}) {
  const native = window.lindyWindows || window.webkit?.messageHandlers?.lindy;
  if (!native) throw Error("engine_interrupted");
  const res = await native.postMessage({action, args, workspace:state.workspace});
  if (!res?.ok) throw Error(res?.error || "operation_failed");
  return res.value;
}

function visibleItems() {
  let items = state.route === "search" ? [...(state.matches || [])] :
      state.items.filter(i => state.route === "inbox" ? i.status === "candidate" : i.status === "active");
  if (state.topic) items = items.filter(i => i.topic === state.topic);
  if (state.kind && ["library","search"].includes(state.route)) items = items.filter(i => i.kind === state.kind);
  if (state.route === "library" || state.route === "search") {
    if (state.sort === "title") items.sort((a,b) => a.title.localeCompare(b.title, "zh-CN"));
    else if (state.sort === "created") items.sort((a,b) => localDate(a.created) - localDate(b.created));
    else if (state.sort === "updated") items.sort((a,b) => localDate(b.updated) - localDate(a.updated));
  }
  return items;
}
function snapshot(data) {
  const sequence = ++pageSerial;
  const changed = state.workspace !== data.workspace;
  if (changed) {
    topicColors = new Map();
    state.query = state.topic = state.kind = state.id = state.sourceQuery = state.sourceFilter = "";
    state.detail = state.sources = state.agents = state.matches = null;
    state.changes.clear();
    notifyDraft();
    state.waiting = [];
    state.tasks = [];
    state.route = "atlas";
    state.inspector = true;
    state.sort = "updated";
    searchID++;
    chosenID++;
  }
  for (const key of ["workspace","libraries","items","version","scope","connected","more","pending","total","topics","snapshotId","agentVersion"]) state[key] = data[key];
  for (const card of state.items) {
    if (!topicColors.has(card.topic)) topicColors.set(card.topic, topicColors.size);
  }
  for (const {name} of data.topics) {
    if (!topicColors.has(name)) topicColors.set(name, topicColors.size);
  }
  if (!data.topics.some(i => i.name === state.topic)) state.topic = "";
  state.ready = true;
  byId("loading").hidden = true;
  byId("shell").hidden = false;
  state.loadingPages = data.more;
  if (data.more) loadPages(sequence, data.nextOffset);
}

async function loadPages(sequence, offset) {
  try {
    while (state.more && sequence === pageSerial) {
      const page = await api("browse",{scope:state.scope,offset,snapshotId:state.snapshotId});
      if (sequence !== pageSerial) return;
      if (page.nextOffset <= offset || page.snapshotId !== state.snapshotId) throw Error("items_changed");
      state.items.push(...page.items);
      offset = page.nextOffset;
      state.more = page.more;
    }
    if (sequence !== pageSerial) return;
    state.loadingPages = false;
    if (usesInspector() && state.route !== "search") render({keepToolbar:true});
  } catch (error) {
    if (sequence !== pageSerial) return;
    state.loadingPages = false;
    if (error.message.startsWith("rules_")) {
      try { await refresh(); } catch (failure) { locked(failure); }
    } else report(error);
  }
}

async function choose(id, openInspector = false) {
  const seq = ++chosenID;
  state.id = id || "";
  if (openInspector) state.inspector = true;
  if (state.detail?.id !== id) state.detail = null;
  atlas?.choose(id);
  document.querySelectorAll(".memory-row").forEach(b => b.setAttribute("aria-current", b.dataset.id === id));
  const toggle = byId("toolbar").querySelector('[data-action="inspector"]');
  if (toggle) {
    toggle.setAttribute("aria-pressed", state.inspector);
    toggle.title = state.inspector ? "隐藏详情" : "显示详情";
  }
  renderInspector();
  if (!id || !state.inspector || !usesInspector()) return;
  try {
    const data = await api("get", {id});
    if (seq !== chosenID || state.id !== id) return;
    state.detail = data;
    renderInspector();
  } catch (error) {
    if (seq !== chosenID) return;
    state.detail = null;
    state.id = "";
    renderInspector();
    if (error.message === "knowledge_not_accessible") {
      state.items = state.items.filter(i => i.id !== id);
      if (state.matches) state.matches = state.matches.filter(i => i.id !== id);
      render();
    }
    report(error);
  }
}

function render(options = {}) {
  const run = ++serial;
  stopMenu();
  atlas?.destroy();
  atlas = null;
  const el = byId("view");
  el.replaceChildren();
  byId("shell").classList.toggle("folded", !state.sidebar);
  if (!options.keepToolbar) renderToolbar();
  renderSidebar();
  const items = visibleItems();
  if (usesInspector()) {
    if (!items.some(i => i.id === state.id)) {
      state.id = items[0]?.id || "";
      state.detail = null;
    }
    renderInspector();
    if (!items.length && state.loadingPages && state.route !== "search") {
      el.innerHTML = '<div class="empty">' + pulse() + '正在载入更多记忆</div>';
    } else if (state.route === "atlas") {
      if (items.length) atlasView(items);
      else el.innerHTML = emptyLibrary();
    } else listView(items);
    choose(state.id);
  } else {
    chosenID++;
    renderInspector();
    renderPage(run).catch(error => {
      if (run === serial) el.innerHTML = emptyState("exception","无法打开此页面",explain(error),button("refresh","重试","refresh"));
    });
  }
}

function nav(route, extras = {}) {
  if (!Object.hasOwn(sections, route)) return;
  clearTimeout(searchTimer);
  searchID++;
  if (route !== "search") {
    state.query = "";
    state.matches = null;
    state.sort = "updated";
  }
  if (state.route === "sources" && route !== "sources" && state.changes.size && !extras.discard) {
    confirmDiscard(() => nav(route, {...extras, discard:true}));
    return;
  }
  state.changes.clear();
  notifyDraft();
  state.route = route;
  state.kind = "";
  state.listPage = 0;
  state.topic = "";
  Object.assign(state, extras);
  render();
}
const transient = error => ["busy","catalog_busy","engine_interrupted","database_error"].includes(error.message);
async function backgroundRead(name) {
  const workspace = state.workspace;
  try { return await api(name); }
  catch (error) {
    if (!transient(error)) throw error;
    await new Promise(resolve => setTimeout(resolve,180));
    if (state.workspace !== workspace || !state.ready) return null;
    return api(name);
  }
}
function syncFailed(error) {
  if (!transient(error) || (!draftChanged && !state.changes.size)) {
    locked(error);
    return;
  }
  recovery.innerHTML = emptyState("shield","正在保护未保存的修改",
    "暂时无法核对记忆库。修改仍保留在窗口中，重新连接后可继续编辑。若访问权限已改变，将关闭编辑器。",
    button("resumeDraft","重新连接","refresh","btn primary") + button("abandonDraft","放弃修改","","btn flat"));
  if (!recovery.open) recovery.showModal();
  recovery.querySelector("button").focus();
}
async function refresh({quiet = false, id = "", route = ""} = {}) {
  const workspace = state.workspace;
  const data = quiet ? await backgroundRead("refresh") : await api("refresh");
  if (!data || workspace !== state.workspace) return;
  const scopeChanged = data.scope !== state.scope;
  const newPending = data.pending - state.pending;
  if (scopeChanged) {
    state.detail = state.sources = null;
    state.changes.clear();
    notifyDraft();
    state.waiting = [];
    state.matches = null;
    if (byId("modal").open) closeModal();
  }
  if (quiet && !scopeChanged && !["agents","sources"].includes(state.route) &&
      data.snapshotId === state.snapshotId && data.connected === state.connected &&
      JSON.stringify(state.libraries) === JSON.stringify(data.libraries)) {
    state.agentVersion = data.agentVersion;
    return;
  }
  if (quiet && !scopeChanged && data.connected === state.connected &&
      (modal.open || state.route === "sources" && state.changes.size)) return;
  snapshot(data);
  if (id) state.id = id;
  if (route) nav(route, {id, inspector:true});
  else if (state.route === "search" && state.query) await runSearch(state.query);
  else render();
  if (scopeChanged && quiet) toast("访问权限有变化，已重新读取。");
  else if (quiet && newPending > 0) toast(`收到 ${newPending} 条新建议，可在「待确认」中核对`);
}

let watching = false;
async function watchActivity() {
  if (!state.ready || !state.active || watching || submitting || state.loadingPages || recovery.open) return;
  watching = true;
  const workspace = state.workspace;
  try {
    const change = await backgroundRead("signal");
    if (!change || workspace !== state.workspace || !state.active || submitting) return;
    if (state.scope !== change.scope || state.connected !== change.connected ||
        (change.agentVersion !== state.agentVersion && !modal.open && !state.changes.size)) {
      await refresh({quiet:true});
    }
  } catch (error) {
    if (workspace === state.workspace) syncFailed(error);
  } finally { watching = false; }
}
async function runSearch(query) {
  const sid = ++searchID;
  if (!query.trim()) { if (state.route === "search") nav(beforeSearch); return; }
  const data = await api("search",{query});
  if (sid !== searchID) return;
  const first = state.route !== "search";
  if (first) {
    beforeSearch = state.route;
    state.kind = state.topic = "";
    state.sort = "relevance";
  }
  state.route = "search";
  state.query = query;
  state.matches = data.items;
  state.searchMore = data.more;
  state.listPage = 0;
  state.id = "";
  if (first) {
    const focused = document.activeElement === byId("query");
    const position = byId("query").selectionStart;
    render();
    if (focused) {
      byId("query").focus();
      byId("query").setSelectionRange(position,position);
    }
  } else render({keepToolbar:true});
}

async function turnPage(page) {
  const id = listView(visibleItems(),page);
  if (id) await choose(id);
}
async function action(name, el) {
  const data = el?.dataset || {};
  switch (name) {
    case "resumeDraft":
      if (!recovery.open) break;
      for (const control of recovery.querySelectorAll("button")) control.disabled = true;
      try {
        await refresh({quiet:true});
        recovery.close();
      } catch (error) { syncFailed(error); }
      break;
    case "abandonDraft":
      if (!recovery.open) break;
      if (data.confirm) locked(Error("engine_interrupted"));
      else {
        el.dataset.confirm = "true";
        el.className = "btn danger";
        el.textContent = "确认放弃";
      }
      break;
    case "nav": nav(data.route); break;
    case "topic": nav(["atlas","library","timeline"].includes(state.route) ? state.route : "atlas",{topic:data.topic}); break;
    case "topics": state.topicsOpen = !state.topicsOpen; renderSidebar(); break;
    case "clearTopic": nav(state.route); break;
    case "select": await choose(data.id, true); break;
    case "related":
      if (state.route === "inbox" || !visibleItems().some(i => i.id === data.id) ||
          atlas && !atlas.nodes.some(node => node.card.id === data.id)) nav("atlas",{id:data.id,inspector:true});
      else {
        if (!atlas && ![...document.querySelectorAll(".memory-row")].some(row => row.dataset.id === data.id)) {
          state.id = data.id;
          listView(visibleItems());
        }
        await choose(data.id, true);
        document.querySelector(".memory-row[aria-current=true]")?.scrollIntoView({block:"nearest"});
      }
      break;
    case "sidebar":
      state.sidebar = !state.sidebar;
      byId("shell").classList.toggle("folded", !state.sidebar);
      renderToolbar();
      break;
    case "inspector":
      state.inspector = !state.inspector;
      renderToolbar();
      await choose(state.id);
      break;
    case "refresh":
      if (state.changes.size) confirmDiscard(() => refresh().catch(report));
      else { await refresh(); toast("记忆库已刷新"); }
      break;
    case "prevList": case "nextList":
      await turnPage(state.listPage + (name === "nextList" ? 1 : -1)); break;
    case "plus": atlas?.zoom(1.25); break;
    case "minus": atlas?.zoom(.8); break;
    case "fit": atlas?.reset(); break;
    case "focus": atlas?.choose(state.id,true); break;
    case "labels":
      state.labels = !state.labels;
      if (atlas) { atlas.labels = state.labels; atlas.schedule(); }
      el?.setAttribute("aria-pressed", state.labels); break;
    case "search":
      byId("query")?.focus();
      byId("query")?.select();
      break;
    case "exitSearch": nav(beforeSearch); break;
    case "resetFilter": state.kind = ""; render(); break;
    default:
      if (Object.hasOwn(sections, name)) nav(name);
      else if (await pageAction(name, el)) return;
      else await dialogAction(name, el);
  }
}

function locked(error) {
  if (recovery.open) recovery.close();
  atlas?.destroy();
  atlas = null;
  chosenID++;
  searchID++;
  pageSerial++;
  state.ready = false;
  state.detail = state.sources = state.matches = state.agents = null;
  state.items = [];
  state.waiting = state.topics = state.tasks = [];
  state.changes.clear();
  notifyDraft();
  state.query = state.topic = state.sourceQuery = state.sourceFilter = "";
  state.route = "atlas";
  state.kind = "";
  state.listPage = 0;
  state.id = "";
  if (byId("modal").open) closeModal();
  for (const key of ["sidebar","view","toolbar","inspector"]) byId(key).replaceChildren();
  byId("shell").hidden = true;
  byId("loading").hidden = false;
  byId("loading").innerHTML = emptyState("shield","记忆库暂时不可用",explain(error),button("retry","重试","refresh") + button("workspaces","选择其他库","layers"));
}
async function boot() {
  try {
    state.prefs = await api("preferences");
    applyPreferences();
    snapshot(await api("start"));
    render();
  } catch (error) { locked(error); }
}
async function command(name) {
  try {
    if (name === "deactivate") {
      activationID++;
      state.active = false;
      stopMenu();
      if (state.prefs.privacy) {
        if (byId("modal").open) byId("modal").style.visibility = "hidden";
        byId("privacy").innerHTML = brand(48) + '<b>Lindy</b><span>回到窗口后显示记忆</span>';
        byId("privacy").hidden = false;
      }
      return;
    }
    if (name === "activate") {
      const active = ++activationID;
      state.active = true;
      try {
        if (state.ready && !submitting && !recovery.open) await refresh({quiet:true});
      } catch (error) { syncFailed(error); }
      if (active !== activationID) return;
      byId("modal").style.visibility = "";
      byId("privacy").hidden = true;
      return;
    }
    if (["fullscreen","windowed"].includes(name)) {
      byId("shell").classList.toggle("fullscreen", name === "fullscreen");
      return;
    }
    if (!state.ready || byId("modal").open || recovery.open) return;
    stopMenu();
    await action(name);
  } catch (error) { report(error); }
}
document.addEventListener("click", event => {
  const el = event.target.closest("[data-action]");
  if (!el || el.disabled || submitting) return;
  if (el.closest("#menu")) stopMenu();
  Promise.resolve(el.dataset.action === "retry" ? boot() : action(el.dataset.action,el)).catch(report);
});
document.addEventListener("input", e => {
  if (e.target.id !== "query" || e.isComposing) return;
  clearTimeout(searchTimer);
  searchID++;
  const query = e.target.value;
  searchTimer = setTimeout(() => runSearch(query).catch(report), 160);
});
document.addEventListener("change", e => {
  if (e.target.id === "listPage") turnPage(Math.trunc(Number(e.target.value) || 1)-1).catch(report);
  if (e.target.id === "kindFilter") { state.kind = e.target.value; state.listPage = 0; state.id = ""; render(); }
  if (e.target.id === "sort") { state.sort = e.target.value; state.listPage = 0; state.id = ""; render(); }
});
document.addEventListener("keydown", e => {
  if (e.isComposing || e.defaultPrevented || recovery.open) return;
  if (e.target.id === "listPage" && e.key === "Enter") {
    e.preventDefault();
    e.target.blur();
    return;
  }
  if (byId("modal").open) {
    if (e.key === "Enter" && (windowsHost ? e.ctrlKey : e.metaKey)) {
      e.preventDefault();
      byId("modal").querySelector("form[data-enter=true]")?.requestSubmit();
    }
    return;
  }
  if (e.key === "Escape") {
    if (!byId("menu").hidden) stopMenu();
    else if (state.route === "search") nav(beforeSearch);
    else if (e.target.id === "query") e.target.blur();
    else if (state.topic) nav(state.route);
    else if (atlas) atlas.reset();
    return;
  }
  if (e.target.id === "query" && e.key === "Enter") {
    clearTimeout(searchTimer);
    runSearch(e.target.value).then(() => document.querySelector(".memory-row")?.focus()).catch(report);
    return;
  }
  if (e.target.closest("select,input,textarea") || !state.ready) return;
  if (!byId("menu").hidden) return;
  if (e.key === "/") { e.preventDefault(); command("search"); }
  if (["ArrowUp","ArrowDown"].includes(e.key) && usesInspector() && !atlas) {
    const list = visibleItems(), i = list.findIndex(c => c.id === state.id);
    const next = list[i + (e.key === "ArrowDown" ? 1 : -1)];
    if (next) {
      e.preventDefault();
      choose(next.id,true);
      if (!document.querySelector(".memory-row[aria-current=true]")) {
        state.listPage = Math.floor(list.indexOf(next) / PAGE_SIZE);
        listView(list);
      }
      document.querySelector(".memory-row[aria-current=true]")?.focus();
    }
  }
});
for (const media of [darkQuery, motionQuery]) media.addEventListener("change", () => {
  applyPreferences();
  if (state.ready) render();
});
window.Lindy = {command};
if (windowsHost) window.lindyWindows.listen(command);
setInterval(watchActivity, 5000);
boot();
