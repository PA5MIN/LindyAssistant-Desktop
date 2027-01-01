"use strict";

function starRandom(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

function starField(width, height, ratio, light) {
  const sheet = document.createElement("canvas");
  sheet.width = Math.ceil(width * ratio);
  sheet.height = Math.ceil(height * ratio);
  const pen = sheet.getContext("2d");
  pen.scale(ratio, ratio);
  const random = starRandom(7711);
  const grid = Float32Array.from({ length: 65536 }, random);
  function noise(x, y) {
    const X = Math.floor(x), Y = Math.floor(y);
    const a = x - X, b = y - Y;
    const u = a * a * (3 - 2 * a), v = b * b * (3 - 2 * b);
    const k = (Y * 256 + X) & 65535;
    return (1 - v) * (grid[k] * (1 - u) + grid[(k + 1) & 65535] * u)
         + v * (grid[(k + 256) & 65535] * (1 - u) + grid[(k + 257) & 65535] * u);
  }
  const clouds = document.createElement("canvas");
  clouds.width = Math.ceil(width / 2);
  clouds.height = Math.ceil(height / 2);
  const ctx = clouds.getContext("2d");
  const pixels = ctx.createImageData(clouds.width, clouds.height);
  for (let y = 0; y < clouds.height; y++) {
    for (let x = 0; x < clouds.width; x++) {
      const u = x / clouds.width, v = y / clouds.height;
      const warp = noise(3.8 * u + 50, v * 4) - 0.5;
      const distance = Math.abs((u + 1.4 * v - 1.2) + warp * 0.33);
      const band = Math.exp(-distance * distance * 8);
      const r = Math.min(1, Math.hypot(u - 0.51, v - 0.49) * 1.38);
      let n = 0, amplitude = 0.56, freq = 5.2;
      for (let octave = 0; octave < 6; octave++) {
        n += noise((u + 0.08 * warp) * freq + 76, (v - 0.07 * warp) * freq) * amplitude;
        amplitude *= 0.52;
        freq *= 2.13;
      }
      const w = band * Math.pow(Math.max(0, n - 0.22), 2.35);
      const i = (y * clouds.width + x) * 4;
      const d = (1 - r) * 5 + random() * 1.8 + n * 2.2;
      pixels.data[i] = light ? 238 + d + 40 * w : 8 + d + w * 34;
      pixels.data[i + 1] = light ? 238 + d + 34 * w : 11 + d + w * 43;
      pixels.data[i + 2] = light ? 236 + d + 35 * w : 18 + d * 1.36 + w * 74;
      pixels.data[i + 3] = 255;
    }
  }
  ctx.putImageData(pixels, 0, 0);
  pen.drawImage(clouds, 0, 0, width, height);
  for (let i = 0; i < width * height / 225; i++) {
    const x = random() * width, y = random() * height;
    const f = Math.pow(random(), 7);
    const size = 0.28 + f * 0.78;
    const tinted = random() > 0.85;
    pen.fillStyle = light ? "#746458" : tinted ? "#ffe4af" : "#d6e3ff";
    pen.globalAlpha = (0.14 + f * 0.63) * (light ? 0.49 : 1);
    pen.beginPath();
    pen.arc(x, y, size, 0, Math.PI * 2);
    pen.fill();
    if (f > 0.96) {
      pen.globalAlpha *= 0.44;
      pen.fillRect(x - 2.9, y - 0.32, 5.8, 0.64);
      pen.fillRect(x - 0.32, y - 2.9, 0.64, 5.8);
    }
  }
  return sheet;
}

function diagramGroups(cards) {
  const map = new Map();
  for (const card of cards) {
    if (!map.has(card.topic)) map.set(card.topic, []);
    map.get(card.topic).push(card);
  }
  return [...map.values()];
}

const layoutCenters = [
  [], [[.5, .49]], [[.32, .34], [.68, .66]],
  [[.5, .28], [.25, .71], [.75, .71]],
  [[.27, .27], [.73, .27], [.73, .73], [.27, .73]],
  [[.5, .49], [.21, .22], [.78, .23], [.775, .76], [.22, .755]]
];

function layoutAtlas(items, width, height, colorFor) {
  const groups = diagramGroups(items);
  const nodes = [], edges = [], hubs = new Map(), cross = [];
  const cols = Math.max(2, Math.round(Math.sqrt(groups.length * width / height)));
  const rows = Math.ceil(groups.length / cols);
  const random = starRandom(616);
  groups.forEach((group, index) => {
    const [cx, cy] = layoutCenters[groups.length]?.[index] ||
      [((index % cols) + 0.5) / cols, (Math.floor(index / cols) + 0.5) / rows];
    const reach = ([0, .34, .22, .178, .157, .128][groups.length] || .39 / Math.max(cols, rows)) *
                  (groups.length === 5 && index === 0 ? 1.19 : 1);
    const start = [-2.67, -2.32, -2.08, -2.9, -2.78][index % 5];
    const points = group.map((card, pos) => {
      const angle = pos > 0 && group.length <= 8 ? start + (pos - 1) / (group.length - 1) * Math.PI * 2
                                                   : start + pos * 2.39996;
      const depth = pos === 0 ? 0 : group.length <= 8 ? .84 + random() * .26
                                                      : Math.sqrt(pos / (group.length - 1));
      const dx = Math.cos(angle + random() * .31) * reach * depth;
      const dy = Math.sin(angle + random() * .25) * reach * depth;
      const p = {
        card, color: colorFor(card.topic), hub: pos === 0, position: pos,
        x: (cx + dx) * width, y: (cy + dy) * height,
        r: pos === 0 ? 6 : 2.65 + random() * 1.6, index: nodes.length
      };
      nodes.push(p);
      if (card.source && !hubs.has(card.source)) hubs.set(card.source, p);
      for (const page of card.also || []) cross.push([p, page]);
      return p;
    });
    for (const [i, point] of points.entries()) {
      if (!i) continue;
      let nearest = points[0], distance = Infinity;
      for (let j = 0; j < i; j++) {
        const next = Math.hypot(points[j].x - point.x, points[j].y - point.y);
        if (next < distance) { nearest = points[j]; distance = next; }
      }
      const target = points.length <= 7 ? points[0] : nearest;
      edges.push([target, point, point.card.source && point.card.source === target.card.source ? "source" : "topic"]);
      if (points.length <= 7 && i > 1 && i % 3 !== 0) edges.push([points[i - 1], point, "near"]);
    }
  });
  for (const [point, page] of cross) {
    const anchor = hubs.get(page);
    if (anchor && anchor.card.topic !== point.card.topic) edges.push([point, anchor, "reference"]);
  }
  return {nodes, edges};
}

class SkyAtlas {
  constructor(element, options) {
    this.element = element;
    this.options = options;
    this.canvas = element.querySelector("canvas");
    this.ctx = this.canvas.getContext("2d");
    this.pin = element.querySelector(".pulse");
    this.tip = element.querySelector(".sky-tip");
    this.pan = {x: 0, y: 0, k: 1};
    this.selected = options.selected;
    this.labels = options.labels;
    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(element);
    this.resize();
    this.events();
  }

  destroy() {
    this.resizeObserver.disconnect();
    cancelAnimationFrame(this.animation);
    cancelAnimationFrame(this.paint);
    clearTimeout(this.tooltipTimer);
    this.element = null;
  }

  resize() {
    if (!this.element) return;
    const w = this.element.clientWidth, h = this.element.clientHeight;
    if (!w || !h || (w === this.w && h === this.h)) return;
    this.w = w;
    this.h = h;
    this.ratio = Math.min(2.5, window.devicePixelRatio || 1);
    this.canvas.width = Math.round(w * this.ratio);
    this.canvas.height = Math.round(h * this.ratio);
    this.ctx.setTransform(this.ratio, 0, 0, this.ratio, 0, 0);
    this.backdrop = starField(w, h, this.ratio, this.options.light);
    const {nodes, edges} = layoutAtlas(this.options.items, w, h - 70, this.options.color);
    this.nodes = nodes;
    this.edges = edges;
    this.clamp();
    this.draw();
  }

  schedule() {
    if (!this.paint) this.paint = requestAnimationFrame(() => { this.paint = null; this.draw(); });
  }

  clamp() {
    for (const [key, limit] of [["x", this.w], ["y", this.h]]) {
      const offset = limit * this.pan.k * .49;
      this.pan[key] = Math.min(offset, Math.max(-offset, this.pan[key]));
    }
  }

  moveTo(target, duration = 320) {
    cancelAnimationFrame(this.animation);
    const from = {...this.pan};
    const start = performance.now();
    const animate = time => {
      if (!this.element) return;
      const progress = this.options.reduced || !duration ? 1 : Math.min(1, Math.max(0, (time - start) / duration));
      const e = 1 - Math.pow(1 - progress, 3);
      for (const key of ["k", "x", "y"]) this.pan[key] = from[key] + e * (target[key] - from[key]);
      this.clamp();
      this.schedule();
      if (progress < 1) this.animation = requestAnimationFrame(animate);
    };
    this.hideTip();
    animate(start);
  }

  zoom(factor, x = this.w / 2, y = this.h / 2, smooth = true) {
    const k = Math.min(4, Math.max(.52, this.pan.k * factor));
    const cx = x - this.w / 2, cy = y - this.h / 2;
    this.moveTo({k, x: cx - (cx - this.pan.x) * k / this.pan.k,
                    y: cy - (cy - this.pan.y) * k / this.pan.k}, smooth ? 220 : 0);
  }

  reset() { this.moveTo({x: 0, y: 0, k: 1}); }

  choose(id, focus = false) {
    this.selected = id;
    const node = this.nodes?.find(p => p.card.id === id);
    if (node) {
      this.canvas.setAttribute("aria-label", `星图。已选择${node.card.title}。方向键切换记忆，回车键聚焦，空格键打开详情。`);
      if (focus || node.sx < 28 || node.sy < 28 || node.sx > this.w - 28 || node.sy > this.h - 70) {
        const k = focus ? Math.max(1.68, this.pan.k) : this.pan.k;
        this.moveTo({x: (this.w / 2 - node.x) * k, y: (this.h / 2 - node.y - 27) * k, k});
      }
    }
    this.schedule();
  }

  hit(x, y) {
    let point = null, near = 21;
    for (const p of this.nodes) {
      const distance = Math.hypot(x - p.sx, y - p.sy);
      if (distance < near) { near = distance; point = p; }
    }
    if (point) return point;
    return this.nodes.find(p => p.label && x >= p.label.x && x <= p.label.x + p.label.w &&
                            y >= p.label.y && y <= p.label.y + p.label.h);
  }

  hideTip() {
    if (!this.tip) return;
    this.tip.hidden = true;
    clearTimeout(this.tooltipTimer);
  }

  hover(node) {
    if (node === this.hovered) return;
    this.hovered = node;
    this.hideTip();
    this.canvas.style.cursor = node ? "pointer" : "grab";
    this.schedule();
    if (!node || node.card.id === this.selected) return;
    this.tooltipTimer = setTimeout(() => {
      if (!this.element || this.drag) return;
      this.tip.querySelector("b").textContent = node.card.title;
      this.tip.querySelector("p").textContent = node.card.preview;
      this.tip.style.setProperty("--color", node.color);
      this.tip.hidden = false;
      this.tip.style.left = Math.min(this.w - this.tip.offsetWidth - 15, Math.max(15, node.sx + 20)) + "px";
      this.tip.style.top = (node.sy > this.h / 2 ? node.sy - this.tip.offsetHeight - 15 : node.sy + 24) + "px";
    }, 440);
  }

  events() {
    const c = this.canvas;
    c.addEventListener("pointerdown", e => {
      if (e.button !== 0) return;
      cancelAnimationFrame(this.animation);
      this.hideTip();
      c.setPointerCapture(e.pointerId);
      c.style.cursor = "grabbing";
      this.drag = {x: e.clientX, y: e.clientY, origin: {...this.pan}, moved: false};
    });
    c.addEventListener("pointermove", e => {
      if (!this.drag) { this.hover(this.hit(e.offsetX, e.offsetY)); return; }
      const dx = e.clientX - this.drag.x, dy = e.clientY - this.drag.y;
      if (Math.hypot(dx, dy) > 3) this.drag.moved = true;
      if (this.drag.moved) {
        this.pan.x = this.drag.origin.x + dx;
        this.pan.y = this.drag.origin.y + dy;
        this.clamp();
        this.schedule();
      }
    });
    c.addEventListener("pointerup", e => {
      if (!this.drag) return;
      const node = this.hit(e.offsetX, e.offsetY);
      if (!this.drag.moved && node) this.options.select(node.card.id);
      this.drag = null;
      this.hovered = null;
      c.style.cursor = "grab";
      this.hover(node);
    });
    c.addEventListener("pointercancel", () => { this.drag = null; this.hover(null); c.style.cursor = "grab"; });
    c.addEventListener("pointerleave", () => this.hover(null));
    c.addEventListener("dblclick", e => {
      const node = this.hit(e.offsetX, e.offsetY);
      if (node) this.choose(node.card.id, true);
      else this.reset();
    });
    c.addEventListener("wheel", e => {
      e.preventDefault();
      this.zoom(Math.exp(-Math.max(-80, Math.min(80, e.deltaY)) * (e.ctrlKey ? .018 : .004)), e.offsetX, e.offsetY, false);
    }, {passive: false});
    let gestureScale = 1;
    c.addEventListener("gesturestart", e => { e.preventDefault(); gestureScale = 1; });
    c.addEventListener("gesturechange", e => {
      e.preventDefault();
      this.zoom(e.scale / gestureScale, undefined, undefined, false);
      gestureScale = e.scale;
    });
    c.addEventListener("keydown", e => {
      const p = this.nodes.find(n => n.card.id === this.selected) || this.nodes[0];
      if (!p) return;
      const vectors = {ArrowUp:[0,-1], ArrowDown:[0,1], ArrowRight:[1,0], ArrowLeft:[-1,0]};
      if (vectors[e.key]) {
        const [x, y] = vectors[e.key];
        const score = n => {
          const dx = n.x - p.x, dy = n.y - p.y;
          const projection = x * dx + y * dy;
          return projection > 0 ? (dx * dx + dy * dy) / projection : Infinity;
        };
        const node = [...this.nodes].sort((a,b) => score(a) - score(b))[0];
        if (Number.isFinite(score(node))) this.options.select(node.card.id);
      } else if (e.key === "Enter") this.choose(p.card.id, true);
      else if (e.key === " ") this.options.select(p.card.id);
      else if (e.key === "=" || e.key === "+") this.zoom(1.22);
      else if (e.key === "-") this.zoom(.82);
      else if (e.key === "0") this.reset();
      else return;
      e.preventDefault();
      e.stopPropagation();
    });
  }

  draw() {
    if (!this.element || !this.nodes) return;
    const c = this.ctx, {w, h, pan} = this, light = this.options.light;
    c.drawImage(this.backdrop, 0, 0, w, h);
    const current = this.nodes.find(n => n.card.id === this.selected);
    const emphasis = this.hovered || current;
    for (const n of this.nodes) {
      n.sx = (n.x - w / 2) * pan.k + w / 2 + pan.x;
      n.sy = (n.y + 27 - h / 2) * pan.k + h / 2 + pan.y;
      n.radius = (n === current ? 8 : n.r) * Math.min(1.42, Math.max(.7, Math.sqrt(pan.k)));
      if (n.hub && this.nodes.length <= 80) {
        this.halo(n, Math.min(w, h) * .315 * Math.min(pan.k, 1.5), light ? .09 : .087);
      }
    }
    for (const [a, b, type] of this.edges) {
      const direct = a === emphasis || b === emphasis;
      const across = type === "reference";
      const faded = type === "near";
      const alpha = direct ? .81 : faded ? .21 : across ? .39 : .45;
      c.save();
      c.globalAlpha = alpha * (light ? .85 : 1);
      c.beginPath();
      c.moveTo(a.sx, a.sy);
      c.strokeStyle = a.color;
      c.lineWidth = direct ? 1.15 : .8;
      if (across) {
        const blend = c.createLinearGradient(a.sx, a.sy, b.sx, b.sy);
        blend.addColorStop(0, a.color);
        blend.addColorStop(1, b.color);
        c.strokeStyle = blend;
        c.setLineDash([3, 5]);
        c.quadraticCurveTo((a.sx + b.sx) / 2 + (a.sy - b.sy) * .12, (a.sy + b.sy) / 2 + (b.sx - a.sx) * .12, b.sx, b.sy);
      } else {
        if (type === "topic") c.setLineDash([3, 4]);
        c.lineTo(b.sx, b.sy);
      }
      c.stroke();
      c.restore();
    }
    this.pin.hidden = !current;
    if (current) {
      this.pin.style.transform = `translate3d(${current.sx}px,${current.sy}px,0)`;
      this.pin.style.setProperty("--color", current.color);
    }
    const visible = this.nodes.filter(n => n.sx > -30 && n.sx < w + 30 && n.sy > -30 && n.sy < h + 30);
    for (const n of visible) this.drawStar(n, n === current, n === this.hovered);
    this.drawLabels(visible, current);
    this.options.scale(Math.round(pan.k * 100));
  }

  halo(n, r, alpha) {
    const c = this.ctx, g = c.createRadialGradient(n.sx, n.sy, 0, n.sx, n.sy, r);
    g.addColorStop(0, n.color);
    g.addColorStop(.47, n.color + "53");
    g.addColorStop(1, n.color + "00");
    c.save();
    c.globalAlpha = alpha;
    c.fillStyle = g;
    c.fillRect(n.sx - r, n.sy - r, r * 2, r * 2);
    c.restore();
  }

  drawStar(n, active, over) {
    const c = this.ctx, light = this.options.light;
    const r = n.radius * (over && !active ? 1.32 : 1);
    this.halo(n, active ? 73 : r * 7.7, light ? .2 : active ? .45 : .32);
    this.halo(n, r * 3.25, light ? .32 : .69);
    c.save();
    c.translate(n.sx, n.sy);
    const ring = (radius, opacity, width = .9) => {
      c.beginPath();
      c.arc(0, 0, radius, 0, 2 * Math.PI);
      c.strokeStyle = n.color;
      c.globalAlpha = opacity;
      c.lineWidth = width;
      c.stroke();
    };
    if (active) {
      ring(r + 7, .94, 1.1);
      ring(r + 14, .49);
      c.setLineDash([1, 4]);
      ring(r + 20, .61, 1.6);
      c.setLineDash([]);
    } else if (over || n.hub) {
      ring(r + 5, over ? .82 : .44);
    }
    c.globalAlpha = 1;
    const core = c.createRadialGradient(-r * .1, -r * .16, .1, 0, 0, r);
    core.addColorStop(0, light ? n.color : "#fffdfa");
    core.addColorStop(.41, light ? n.color : n.color);
    core.addColorStop(1, n.color + "e9");
    c.fillStyle = core;
    c.beginPath();
    c.arc(0, 0, r, 0, 2 * Math.PI);
    c.fill();
    if (!light && (active || n.hub)) {
      c.fillStyle = "#fff8e2";
      c.globalAlpha = active ? .9 : .73;
      c.beginPath();
      for (let i = 0; i < 4; i++) {
        c.lineTo(0, -r * 1.42);
        c.quadraticCurveTo(r * .075, -r * .075, r * 1.42, 0);
        c.rotate(Math.PI / 2);
      }
      c.fill();
    }
    c.restore();
  }

  drawLabels(nodes, selected) {
    const c = this.ctx, light = this.options.light, k = this.pan.k;
    const priority = n => n === selected ? 0 : n === this.hovered ? 1 : n.hub ? 2 : 3 + n.position;
    const boxes = nodes.map(n => ({x:n.sx - n.radius - 4, y:n.sy - n.radius - 4, w:n.radius * 2 + 8, h:n.radius * 2 + 8}));
    const fits = b => b.x > 9 && b.x + b.w < this.w - 9 && b.y > 10 && b.y + b.h < this.h - 53 &&
      !boxes.some(a => !(b.x > a.x + a.w + 4 || a.x > b.x + b.w + 4 || b.y > a.y + a.h + 2 || a.y > b.y + b.h + 2));
    c.textAlign = "center";
    c.textBaseline = "middle";
    for (const n of [...nodes].sort((a, b) => priority(a) - priority(b))) {
      const active = n === selected, hovering = n === this.hovered;
      n.label = null;
      if (!active && !hovering && (!this.labels || (!n.hub && (k < .79 || (nodes.length > 35 && k < 1.28))))) continue;
      const hub = n.hub && !active && !hovering && k < 1.45 && this.options.items.length > 1;
      const name = hub ? n.card.topic : n.card.title;
      const text = name.length > 13 ? Array.from(name).slice(0, 12).join("") + "…" : name;
      const size = active ? 14 : hub ? 13.5 : hovering ? 13 : 12;
      c.font = `${active || hub ? 600 : 450} ${size}px -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", sans-serif`;
      const w = Math.ceil(c.measureText(text).width) + (active ? 24 : 8);
      const h = active ? 29 : 20;
      const d = active ? n.radius + 25 : n.radius + 10;
      const side = n.sx > this.w / 2 ? -1 : 1;
      const under = n.sy < this.h * .8 ? 1 : -1;
      const first = active || hub || n.position % 2 ? [0, under] : [side, 0];
      const positions = [first, [0, under], [0, -under], [side, 0], [-side, 0], [side, -under], [-side, under]];
      const tries = positions.map(([a, b]) => ({
        x: n.sx + a * (d + w / 2) - w / 2, y: n.sy + b * (d + h / 2) - h / 2, w, h
      }));
      const box = tries.find(fits) || ((active || hovering) && tries[0]);
      if (!box) continue;
      boxes.push(box);
      n.label = box;
      c.save();
      if (active || hovering) {
        c.fillStyle = light ? "#fffefbee" : "#151922ee";
        c.strokeStyle = n.color + (active ? "b3" : "77");
        c.lineWidth = .9;
        c.beginPath();
        c.roundRect(box.x, box.y, w, h, active ? 8 : 5);
        c.fill();
        c.stroke();
      } else {
        c.shadowColor = light ? "#fff" : "#05070b";
        c.shadowBlur = 5;
      }
      c.fillStyle = active || hub || hovering ? n.color : light ? "#4d525d" : "#c0c9d7";
      c.fillText(text, box.x + w / 2, box.y + h / 2 + .7);
      c.restore();
    }
  }
}
