"use strict";
let submitting = false, submitAction = null, previousFocus, draftChanged = false;
const modal = byId("modal"), recovery = byId("recovery");
let draftNotified = false;
function notifyDraft() {
  const value = draftChanged || !!state.changes.size;
  if (draftNotified === value) return;
  draftNotified = value;
  api("draft",{dirty:value}).catch(report);
}
function dirty(value) {
  draftChanged = value;
  notifyDraft();
}
function dismiss() {
  if (!draftChanged) { closeModal(); return; }
  const field = byId("discardDraft");
  if (field) {
    field.hidden = false;
    field.querySelector("button").focus();
  }
}
modal.addEventListener("input", () => { if (modal.classList.contains("editor")) dirty(true); });
function closeModal() {
  dirty(false);
  modal.close();
  modal.replaceChildren();
  modal.className = "";
  submitAction = null;
  previousFocus?.focus?.({preventScroll:true});
}
function dialog(title, content, options = {}) {
  stopMenu();
  if (!modal.open) previousFocus = document.activeElement;
  const {ok, danger, cancel = "取消", enter = true, cls = "", submit} = options;
  submitAction = submit;
  modal.className = cls;
  modal.innerHTML = `<form autocomplete="off" data-enter="${enter}">
    <header class="modal-head"><h2 id="dialogTitle">${esc(title)}</h2>${glyph("close","关闭","x")}</header>
    <section class="modal-body scroll">${content}</section>
    <p id="formError" role="alert" hidden></p>
    ${cls.split(" ").includes("editor") ? `<div id="discardDraft" class="row" hidden><span class="grow">要放弃未保存的内容吗？</span>
      ${button("keepDraft","继续编辑","","btn flat")}${button("discardDraft","放弃","","btn danger")}</div>` : ""}
    ${ok ? `<footer><span class="grow caption">${enter ? shortcut("↵") + " 确认" : ""}</span>${button("close",cancel,"","btn flat")}
      <button type="submit" class="btn ${danger ? "danger" : "primary"}">${esc(ok)}</button></footer>` : ""}
    </form>`;
  if (!modal.open) modal.showModal();
  modal.querySelector("[autofocus]")?.focus();
}
modal.addEventListener("cancel", e => {
  e.preventDefault();
  if (!submitting) dismiss();
});
recovery.addEventListener("cancel", e => e.preventDefault());
modal.addEventListener("submit", async e => {
  e.preventDefault();
  if (submitting || !submitAction || !modal.open) return;
  const form = e.target, btn = form.querySelector('[type="submit"]');
  const values = new FormData(form);
  byId("formError").hidden = true;
  submitting = true;
  btn.disabled = true;
  const before = btn.textContent;
  btn.innerHTML = pulse();
  try {
    await submitAction(values);
    if (form.isConnected) closeModal();
  } catch (error) {
    report(error);
  } finally {
    submitting = false;
    btn.disabled = false;
    btn.textContent = before;
  }
});

function stopMenu() {
  byId("menu").hidden = true;
  byId("menu").replaceChildren();
}
function showMenu(el, entries) {
  const menu = byId("menu");
  menu.innerHTML = entries.map(item => item === null ? rule :
    button(item[0],item[1],item[2],"menu-item " + (item[3] || ""),'role="menuitem"')).join("");
  menu.hidden = false;
  const rect = el.getBoundingClientRect();
  menu.style.left = Math.max(10, Math.min(rect.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 10)) + "px";
  menu.style.top = Math.max(10, Math.min(rect.bottom + 5, innerHeight - menu.offsetHeight - 10)) + "px";
  menu.querySelector("button")?.focus();
}
document.addEventListener("pointerdown", e => {
  if (!e.target.closest("#menu,[data-action=memoryMenu]")) stopMenu();
});
byId("menu").addEventListener("keydown", e => {
  if (!["ArrowDown","ArrowUp"].includes(e.key)) return;
  e.preventDefault();
  e.stopPropagation();
  const opts = [...byId("menu").querySelectorAll("button")];
  opts[(opts.indexOf(document.activeElement) + (e.key === "ArrowUp" ? -1 : 1) + opts.length) % opts.length].focus();
});
window.addEventListener("resize",stopMenu);
const input = (name,label,value,max = 180,hint = "",extra = "") =>
  `<label class="field"><span>${label}</span><input required name="${name}" maxlength="${max}" placeholder="${esc(hint)}" value="${esc(value)}" ${extra}></label>`;
function note(ic, html, style = "") {
  return `<div class="note ${style}">${icon(ic,17)}<div>${html}</div></div>`;
}
const formText = (values, name) => String(values.get(name) || "").trim();
const lines = (values, name) => formText(values,name).split(/\r?\n/).map(s => s.trim()).filter(Boolean);

function confirmDiscard(next) {
  dialog("放弃尚未保存的授权变更？", "<p>此操作不会影响已生效的页面权限。</p>", {
    ok:"放弃更改", danger:true, submit:async () => { state.changes.clear(); closeModal(); next(); }
  });
}

function editor(mode, source) {
  const fresh = mode === "create", correcting = mode === "correct", approving = mode === "approve";
  const item = fresh ? null : state.detail;
  if (!fresh && !item) return;
  const title = {create:"新建记忆",edit:"编辑记忆",approve:"采纳为正式记忆",correct:"人工纠正"}[mode];
  const info = correcting ? note("correct","将以新判断替代当前条目。原判断退出检索，仍可在纠正详情中核对。","emphasis") :
      approving ? note("condition","请核对内容、条件与例外。采纳后，获准检索这个库的 Agent 可以读取这条记忆。") :
      source ? note("source",`依据《${esc(source.page)}》的当前主文。保存时将再次核对指纹。`) :
      item?.source ? note("source",`将保留《${esc(item.source)}》及关联依据。`) : "";
  const choices = [...new Set(state.items.map(i => i.topic))].slice(0,150);
  const fields = `${info}
      ${input("title","标题",item?.title,180,"给这条记忆起个名字","autofocus")}
      <div class="form-row">
       ${input("topic","主题", item?.topic || state.topic,80,"例如 摄影",'list="topicList"')}
       <datalist id="topicList">${choices.map(v => `<option value="${esc(v)}"></option>`).join("")}</datalist>
       ${fresh || approving ? `<label class="field"><span>类型</span><select name="kind">${typeOptions()}</select></label>` : ""}
      </div>
      <label class="field"><span>内容</span><textarea required name="content" rows="5" maxlength="32000" placeholder="写下你想在未来想起的判断、做法或经历…">${esc(item?.content)}</textarea></label>
      <div class="form-row">
        <label class="field"><span>适用条件 <small>可选</small></span><textarea name="conditions" rows="2" placeholder="每行一个条件">${esc(item?.conditions.join("\n"))}</textarea></label>
        <label class="field"><span>例外情况 <small>可选</small></span><textarea name="exceptions" rows="2" placeholder="哪些情况需要另作判断">${esc(item?.exceptions.join("\n"))}</textarea></label>
      </div>
      <div class="form-hint">${icon("lock",13)} 保存到${esc(activeLibrary().name)}${state.workspace === "demo" ? "（示例库）" : ""} · ${item ? "当前版本 " + item.revision : "本机存储"}</div>`;
  dialog(title,fields,{cls:"editor", ok:approving ? "确认采纳" : correcting ? "确认纠正" : fresh ? "保存记忆" : "保存修改",
    submit: async values => {
      const data = {title:formText(values,"title"),topic:formText(values,"topic"),content:formText(values,"content"),
                    conditions:lines(values,"conditions"),exceptions:lines(values,"exceptions")};
      if (fresh || approving) data.kind = values.get("kind");
      if (item) Object.assign(data,{id:item.id,revision:item.revision});
      if (source) Object.assign(data,{source:source.page,fingerprint:source.fingerprint});
      const saved = await api(mode,data);
      closeModal();
      const pending = item?.status === "candidate" && !approving;
      const route = pending ? "inbox" : ["library","timeline"].includes(state.route) ? state.route : "atlas";
      await refresh({id:saved.id,route});
      toast(approving ? "已采纳，加入正式记忆" : correcting ? "已保存人工纠正" : "记忆已保存");
    }});
}

function withdraw(reject) {
  const item = state.detail;
  if (!item) return;
  const label = reject ? "略过候选" : "撤回记忆";
  dialog(`确定${label}？`,`<p>《${esc(item.title)}》将从${reject ? "待确认列表" : "星图和检索结果"}中移除，数据库中保留撤回记录。此处无法恢复。</p>`,
    {ok:label,danger:true,enter:false,submit: async () => {
      await api(reject ? "reject" : "retract", {id:item.id,revision:item.revision});
      closeModal();
      state.detail = null;
      await refresh();
      toast(reject ? "已略过候选" : "已撤回记忆");
    }});
}

function original(data, canWrite = false) {
  const body = esc(data.body);
  let shown = body;
  if (!canWrite && state.detail) {
    const phrase = esc(state.detail.content);
    if (phrase && body.includes(phrase)) shown = body.replace(phrase, () => `<mark>${phrase}</mark>`);
  }
  const context = data.changed === true ? note("exception","当前原文与记录时的指纹不同，请先核对更新。","emphasis") : "";
  dialog(data.page,`<div class="original-info">${chip(roleName(data.role,"笔记原文"))} 当前主文 · 引用未展开</div>${context}
    <div class="original">${shown}</div>
    ${data.truncated ? '<p class="caption">仅显示前 36,000 字。请在笔记应用中查看余下内容。</p>' : ""}`,
    {cls:"reader",ok:canWrite ? "从此页记录" : "完成",cancel:canWrite ? "取消" : "关闭",enter:false,
     submit:async () => { if (canWrite) editor("create",data); }});
  requestAnimationFrame(() => modal.querySelector("mark")?.scrollIntoView({block:"center"}));
}

async function workspacePicker() {
  const {libraries} = await api("libraries");
  for (const [key,name] of [["demo","灵感手记"],["personal","我的记忆"]]) {
    if (!libraries.some(lib => lib.key === key)) libraries.push({key,name});
  }
  dialog("切换记忆库",`<div class="libraries">
    ${libraries.map(lib => `<button type="button" class="library-choice" data-action="switch" data-key="${esc(lib.key)}">
      <span class="box-icon">${icon(lib.external ? "sources" : lib.key === "demo" ? "sparkle" : "layers")}</span>
      <span class="grow"><b class="cut">${esc(lib.name)}</b><small>${lib.key === "demo" ? "内含虚构手记，用来体验功能" : lib.external ? "已连接笔记目录" : "存放自己记录的内容"}</small></span>
      ${lib.key === state.workspace ? icon("check",17) : icon("right",15)}</button>`).join("")}
    </div>${rule}
    <div class="row">${button("newLibrary","新建空白库","new","btn grow") + button("connect","连接笔记库","sources","btn grow")}</div>
    <p class="caption">记忆、来源授权和 Agent 连接随库隔离。切换后原有连接仍可访问其获准的库。</p>`);
}

function libraryEditor(mode) {
  const external = mode === "connect", rename = mode === "rename";
  const info = external ? note("sources","选择包含 pages 或 journals 的 Markdown 笔记目录。首次只收录目录，之后逐页授权。Lindy 不改动原文件。") :
    rename ? '<p>修改当前工作区在 Lindy 中显示的名称。</p>' :
    note("layers","新库单独存放记忆，默认没有 Agent 连接。");
  const exclusions = external ? `<label class="field"><span>事先排除页面 <small>可选</small></span>
    <textarea name="exclusions" rows="3" placeholder="每行填写一个标题关键词"></textarea>
    <small>标题包含这些词的页面不会进入目录。排除规则对整个库生效，界面中无法取消。</small></label>` : "";
  dialog(external ? "连接笔记库" : rename ? "重命名记忆库" : "新建空白库",
    info + input("name","库名称",rename ? activeLibrary().name : "",60,"例如 工作札记","autofocus") + exclusions,
    {ok:external ? "选择文件夹…" : rename ? "保存" : "创建",submit:async form => {
      const data = await api(mode,{name:formText(form,"name"),exclusions:lines(form,"exclusions")});
      closeModal();
      snapshot(data);
      nav(external ? "sources" : rename ? "settings" : "atlas");
      toast(external ? "已连接，请选择页面权限" : rename ? "名称已更新" : "空白库已创建");
    }});
}

async function dialogAction(name, el) {
  switch (name) {
    case "close": dismiss(); break;
    case "keepDraft": byId("discardDraft").hidden = true; modal.querySelector("[name=content]").focus(); break;
    case "discardDraft": closeModal(); break;
    case "new": editor("create"); break;
    case "edit": case "approve": case "correct": editor(name); break;
    case "retract": case "reject": withdraw(name === "reject"); break;
    case "evidence": {
      const id = state.id;
      const page = await api("evidence",{id,index:Number(el.dataset.index)});
      if (state.id === id) original(page);
      break;
    }
    case "memoryMenu": {
      if (!byId("menu").hidden) { stopMenu(); return; }
      const pending = state.detail.status === "candidate";
      const entries = [["edit","编辑内容","edit"]];
      if (!pending) entries.push(["showOnMap","在星图中定位","focus"]);
      if (pending) entries.push(["approve","采纳为正式记忆","check"]);
      entries.push(null,[pending ? "reject" : "retract",pending ? "略过候选" : "撤回记忆","reject","red"]);
      showMenu(el, entries);
      break;
    }
    case "showOnMap":
      nav("atlas",{id:state.id,inspector:true});
      atlas?.choose(state.id,true); break;
    case "workspaces":
      if (state.changes.size) confirmDiscard(() => workspacePicker().catch(report));
      else await workspacePicker();
      break;
    case "switch": {
      if (submitting) return;
      submitting = true;
      try {
        const data = await api("switch",{key:el.dataset.key});
        closeModal(); snapshot(data); nav("atlas");
      } finally { submitting = false; }
      break;
    }
    case "connect": case "newLibrary": case "rename": libraryEditor(name); break;
    case "mapHelp": dialog("怎么探索记忆星图？",`<div class="guide">
      <h3>每颗亮星都是一条正式记忆</h3><p>颜色代表主题。点击星点或标签查看内容，双击聚焦。较大的星点是主题内最新的一条记忆。缩小视图时会隐藏部分标签。</p>
      <h3>阅读连线</h3><p>同一主题的记忆聚在一起。实线连接共用笔记的记忆，虚线表示同主题或跨主题的共同依据。连线只显示一部分关系，具体来源请在右侧详情中核对。</p>
      <h3>操作</h3><p>拖动背景平移，双指捏合或滚动缩放。点击星图后可用方向键移动，回车聚焦，按 ${shortcut("0")} 复位。</p>
      </div>`,{ok:"知道了",submit:async()=>{}}); break;
    case "about": dialog("关于 Lindy",`<div class="about">${brand(70)}<strong>Lindy</strong><p>${windowsHost ? "Windows x64" : "macOS"} · 版本 ${esc(state.version)}</p>
      <p>内置 Lindy Assistant 本地运行时<br>软件许可 GPL-3.0-only</p></div>`); break;
  }
}
