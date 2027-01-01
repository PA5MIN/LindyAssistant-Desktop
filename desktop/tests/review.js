const el = s => document.querySelector(s);
const wait = async predicate => {
  for (let i=0; i<160; i++) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve,50));
  }
  throw Error("Review stage " + document.body.innerText.slice(-450));
};
const click = name => el('[data-action="' + name + '"]').click();
const capture = name => window.webkit.messageHandlers.snapshot.postMessage({name});
await wait(() => el(".workspace-text strong")?.textContent === "阳台花园");
el('[data-route="sources"]').click();
await wait(() => el(".scope-choice"));
if (el(".review-queue") || document.body.innerText.includes("排除示例")) throw Error("Unexpected pre-scan state");
click("scan");
await wait(() => el(".review-queue") && el(".review-queue").textContent.includes("什么时候给薄荷浇水"));
await wait(() => !el(".toast"));
await capture("waiting");
click("compare");
await wait(() => el("#modal .comparison .original"));
const content = el("#modal [name=content]");
if (!el(".original").textContent.includes("先摸盆土") || !content.value.includes("每周给薄荷") ||
    !el(".comparison").textContent.includes("雨后暂缓浇水")) throw Error("Review missing source or conditions");
await capture("compare");
content.value = "表面两厘米盆土干透后，再给薄荷浇透水。";
content.dispatchEvent(new Event("input",{bubbles:true}));
click("close");
await wait(() => el("#discardDraft") && !el("#discardDraft").hidden);
click("keepDraft");
await wait(() => el("#discardDraft").hidden);
el("#modal button[type=submit]").click();
await wait(() => el(".paragraph")?.textContent.includes("两厘米盆土") && el(".metadata")?.textContent.includes("版本 2"));
if (!el(".criteria")?.textContent.includes("排水通畅")) throw Error("Renewal lost conditions");
el('[data-route="sources"]').click();
await wait(() => el(".scope-choice"));
if (el(".review-queue")) throw Error("Renewal left an open review");
return "Scanned a changed external note, reviewed side by side, protected a draft and renewed one version";
