const $ = s => document.querySelector(s);
const all = s => [...document.querySelectorAll(s)];
const errors = [];
window.addEventListener("error", e => errors.push(e.message));
window.addEventListener("unhandledrejection", e => errors.push(String(e.reason)));
const wait = async (predicate, task) => {
  for (let i = 0; i < 200; i++) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve,45));
  }
  throw Error(task + " " + errors.join(" ") + " " + document.body.innerText.slice(-420));
};
const title = () => $(".inspector-content h2")?.textContent;
const act = name => $('[data-action="' + name + '"]').click();
const go = route => $('[data-route="' + route + '"]').click();
const snapshot = name => window.webkit.messageHandlers.snapshot.postMessage({name});
const value = (selector, text, event="change") => {
  const node = $(selector);
  node.value = text;
  node.dispatchEvent(new Event(event,{bubbles:true}));
};
await wait(() => $(".total")?.textContent === "3022 条" && $(".badge")?.textContent === "1", "visible totals");
await wait(() => $("canvas") && $(".sky-status")?.textContent.includes("160"), "atlas cap");
go("inbox");
await wait(() => title() === "较早的候选", "pending on last engine page");
go("library");
await wait(() => $("#listPage")?.max === "51" && all(".memory-row").length === 60, "page count");
act("nextList");
await wait(() => $("#listPage")?.value === "2" && title() === "记忆 2962", "next page focused first row");
value("#listPage","51");
await wait(() => all(".memory-row").length === 22 && title() === "记忆 0022", "jump to last");
all(".memory-row").at(-1).click();
await wait(() => title() === "石桥的倒影", "select last item");
act("memoryMenu");
await wait(() => $('[data-action=showOnMap]'), "memory menu");
act("showOnMap");
await wait(() => $("canvas")?.getAttribute("aria-label")?.includes("石桥的倒影") && $("#scale")?.textContent === "168%", "focus outside atlas cap");
await snapshot("scale");
value("#query","石桥的倒影","input");
await wait(() => $("h1")?.textContent === "搜索结果" && title() === "石桥的倒影", "search oldest memory");
go("timeline");
await wait(() => $("#listPage")?.value === "51" && $(".memory-row[aria-current=true]"),"reveal in timeline");
if (!$("#rows h3").textContent.includes("12月1日")) throw Error("Date-only memory was shifted across time zones");
act("related");
await wait(() => $("#listPage")?.value === "1" && title() !== "石桥的倒影" && $(".memory-row[aria-current=true]"), "follow related memory across pages");
await snapshot("timeline-large");
if (errors.length) throw Error(errors.join(" "));
return "3,022 confirmed + 1 pending, 51 pages, search, off-map focus, timeline and cross-page navigation passed";
