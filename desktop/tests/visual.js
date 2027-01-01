const sleep = delay => new Promise(resolve => setTimeout(resolve,delay));
const capture = args => window.webkit.messageHandlers.snapshot.postMessage(args);
const wait = async (until,reason) => {
  for (let i=0; i<120; i++) {
    if (until()) return;
    await sleep(40);
  }
  throw Error(reason);
};
await wait(() => document.querySelector(".inspector-content"), "No demo");
const results = [];
for (const [width,height,name] of [[1440,900,"main"],[1050,690,"small"],[980,640,"minimum"]]) {
  await capture({width,height});
  await wait(() => innerWidth === width && innerHeight === height,"Window size");
  await sleep(270);
  const canvas = document.querySelector("canvas");
  const ctx = canvas.getContext("2d"), original = ctx.fillText;
  const labels = new Map();
  const toggle = document.querySelector("[data-action=labels]");
  toggle.click();
  await sleep(100);
  try {
    ctx.fillText = function (text,x,y,...more) {
      const m = this.measureText(text);
      labels.set(text,{left:x-m.actualBoundingBoxLeft,right:x+m.actualBoundingBoxRight,
                       top:y-m.actualBoundingBoxAscent,bottom:y+m.actualBoundingBoxDescent,x,y});
      original.call(this,text,x,y,...more);
    };
    toggle.click();
    await wait(() => labels.size > 1, "Labels did not return after being hidden");
    await capture({name});
  } finally {
    ctx.fillText = original;
  }
  for (const text of ["蓝调时刻的曝光","植物观察","阅读笔记","旅行灵感","手冲咖啡"]) {
    if (!labels.has(text)) throw Error("Missing focus or topic label at " + width + " " + text);
  }
  const rect = canvas.getBoundingClientRect();
  for (const [text,a] of labels) {
    if (a.left < 0 || a.right > rect.width || a.top < 0 || a.bottom > rect.height) {
      throw Error("Clipped label at " + width + " " + text);
    }
    if (document.elementFromPoint(rect.left + a.x,rect.top + a.y) !== canvas) {
      throw Error("Obscured label at " + width + " " + text);
    }
    for (const [other,b] of labels) {
      if (text !== other && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) {
        throw Error("Overlapping labels at " + width + " " + text + " / " + other);
      }
    }
  }
  results.push(`${width}×${height}  ${labels.size} distinct demo labels drawn, with no overlap, clipping or blocked centers`);
}
return results.join("\n");
