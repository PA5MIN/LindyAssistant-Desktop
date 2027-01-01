const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
for (let i = 0; i < 120; i++) {
  const title = document.querySelector(".inspector-content h2")?.textContent;
  if (title) {
    if (title !== "重启后仍在" || document.querySelector(".total")?.textContent !== "1 条" ||
        document.querySelector(".workspace-text strong")?.textContent !== "我的记忆" ||
        document.querySelector(".paragraph")?.textContent !== "保存后重启并重新读取。") {
      throw Error("Previously active workspace or memory missing after fresh launch");
    }
    await window.webkit.messageHandlers.snapshot.postMessage({name:"ready"});
    for (let j=0; j<300; j++) {
      if (document.querySelector(".badge")?.textContent === "1") {
        document.querySelector('[data-route="inbox"]').click();
        for (let k=0; k<60; k++) {
          if (document.querySelector(".inspector-content h2")?.textContent === "现场候选") {
            return "Fresh process reopened the selected workspace and displayed an incoming MCP proposal";
          }
          await pause(50);
        }
        break;
      }
      await pause(60);
    }
    throw Error("Incoming MCP proposal was not visible");
  }
  await pause(50);
}
throw Error("Fresh application did not load on time");
