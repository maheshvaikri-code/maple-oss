const WIDTH = 214, HEIGHT = 68, END = "__end__", LIMIT = 5000;
const coordinate = value => Math.min(LIMIT, Math.max(0, Math.round(value)));
const title = name => name.replace(/[_-]+/g, " ").trim().replace(/\b\w/g, c => c.toUpperCase()) || name;

// Expand implicit branch returns. Layer by incoming dependencies so unequal
// paths converge below their longest leg, regardless of JSON property order.
export function layout({ nodes, entry }, positions) {
  const names = Object.keys(nodes);
  const links = [];
  function link(from, to, label) {
    if (Object.hasOwn(nodes, from) && (to === END || Object.hasOwn(nodes, to))) {
      links.push({ from, to, label });
    }
  }
  for (const [name, node] of Object.entries(nodes)) {
    if (node.next) link(name, node.next);
    for (const branch of node.fork ?? []) {
      link(name, branch);
      link(branch, node.join);
    }
    // A single connector can represent multiple outcomes with the same destination.
    const outcomes = new Map();
    for (const [label, target] of Object.entries(node.routes ?? {})) {
      if (!outcomes.has(target)) outcomes.set(target, []);
      outcomes.get(target).push(label);
    }
    for (const [target, labels] of outcomes) link(name, target, labels.join(" / "));
  }
  const incoming = new Map(names.map(name => [name, 0]));
  for (const { to } of links) if (to !== END) incoming.set(to, incoming.get(to) + 1);
  const rows = [];
  let ready = names.filter(name => !incoming.get(name));
  while (incoming.size) {
    // A bounded cycle or an incomplete draft can have no unblocked node.
    if (!ready.length) ready.push(incoming.has(entry) ? entry : incoming.keys().next().value);
    // Wrap very wide drafts before their x coordinates exceed LIMIT.
    for (let i = 0; i < ready.length; i += 16) rows.push(ready.slice(i, i + 16));
    const next = [];
    for (const name of ready) {
      incoming.delete(name);
      for (const { from, to } of links) {
        if (from !== name || !incoming.has(to)) continue;
        incoming.set(to, incoming.get(to) - 1);
        if (!incoming.get(to)) next.push(to);
      }
    }
    ready = next;
  }
  const points = new Map();
  const spacing = Math.min(144, Math.floor((LIMIT - 80) / Math.max(1, rows.length - 1)));
  const center = 128 + 153 * (Math.max(2, ...rows.map(row => row.length)) - 1);
  rows.forEach((row, i) => row.forEach((name, j) => {
    const x = center + (2 * j - row.length + 1) * 153;
    points.set(name, Object.hasOwn(positions, name) ? [...positions[name]] : [x, 80 + i * spacing]);
  }));
  if (links.some(link => link.to === END)) {
    const bottom = Math.max(...Array.from(points.values(), p => p[1]));
    points.set(END, [center, bottom + 144]);
  }
  return { points, links };
}

function html(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function svg(tag, attrs) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  return element;
}

const glyphs = {
  fork: "M12 3v6m-7 6v-3q0-3 3-3h8q3 0 3 3v3M2 15h6v6H2zM16 15h6v6h-6z",
  condition: "M12 2 22 12 12 22 2 12Z M12 17v-4l-4-4m4 4 4-4",
  task: "M4 3h16v18H4zM8 8h8m-8 4h8m-8 4h4",
  verify: "M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM8 12l3 3 5-6",
  duplicate: "M9 9h12v12H9z M5 15H3V3h12v2",
  payment: "M2 5h20v14H2zM2 10h20M6 15h4",
  review: "M11 13a5 5 0 1 0 0-10 5 5 0 0 0 0 10ZM2 21q0-8 9-8m4 5 2 2 5-6",
};

function icon(kind) {
  const image = svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" });
  image.append(svg("path", { d: glyphs[kind] }));
  return image;
}

function card(name, node, joined, guarded, selected) {
  const type = node.fork ? "fork" : node.routes ? "condition" : "task";
  const kind = type !== "task" ? type :
    ["verify", "duplicate", "payment", "review"].find(word => name.includes(word)) ?? "task";
  const subtitle = [joined && "Join", title(type)].filter(Boolean).join(" · ");
  const button = html("button", "flow-node");
  button.type = "button";
  button.dataset.name = name;
  button.title = name;
  button.setAttribute("aria-pressed", String(selected));
  const picture = html("span", "flow-icon " + kind);
  picture.append(icon(kind));
  const copy = html("span", "flow-copy");
  copy.append(html("strong", "", title(name)), html("span", "", subtitle));
  button.append(picture, copy);
  if (guarded) {
    const shield = html("span", "flow-shield");
    shield.setAttribute("role", "img");
    shield.setAttribute("aria-label", "Guarded");
    shield.title = "Guarded by stage policy";
    shield.append(icon("verify"));
    button.append(shield);
  }
  return button;
}

// Rounded orthogonal links for forward paths. Return paths skirt the cards.
function connector([x, y], [u, v]) {
  x += WIDTH / 2;
  u += WIDTH / 2;
  y += HEIGHT + 4;
  v -= 5;
  const mid = (y + v) / 2;
  const sign = Math.sign(u - x);
  if (v <= y + 12) {
    const side = Math.max(x, u) + WIDTH / 2 + 44;
    return [`M${x} ${y} v14 H${side} V${v - 14} H${u} V${v}`, side, mid];
  }
  const r = Math.min(13, Math.abs(u - x) / 2, (v - y) / 2);
  return [`M${x} ${y} V${mid-r} q0 ${r} ${r*sign} ${r} H${u-r*sign} q${r*sign} 0 ${r*sign} ${r} V${v}`, (x+u)/2, mid];
}

function place(element, x, y) {
  element.style.left = x + "px";
  element.style.top = y + "px";
}

const arrows = new Map([["ArrowUp", [0,-1]], ["ArrowDown", [0,1]],
  ["ArrowLeft", [-1,0]], ["ArrowRight", [1,0]]]);

/** Render immutable snapshots. The host commits edits through move and drop. */
export function createCanvas(element, { select, move, drop, overview }) {
  const layer = html("div", "flow-layer");
  const wires = svg("svg", { class: "flow-wires", "aria-hidden": "true" });
  const marker = (element.id || "thread") + "-tip";
  const tip = svg("marker", { id: marker, markerWidth: 8, markerHeight: 8,
    refX: 8, refY: 4, orient: "auto", markerUnits: "userSpaceOnUse" });
  tip.append(svg("path", { d: "M0 0 8 4 0 8Z", fill: "#64778e" }));
  const cards = new Map();
  let points = new Map(), links = [], readonly = true, drag;
  let scale = 1, tx = 0, ty = 0;
  element.classList.add("canvas");
  element.replaceChildren(layer);

  let group = new Set();
  const frame = svg("rect", { class: "map-frame" });

  function drawOverview() {
    if (!overview || !points.size) return;
    const xs = Array.from(points.values(), p => p[0]);
    const ys = Array.from(points.values(), p => p[1]);
    const left = Math.min(...xs) - 40, top = Math.min(...ys) - 40;
    overview.setAttribute("viewBox", [left, top, Math.max(...xs) - left + WIDTH + 60,
      Math.max(...ys) - top + HEIGHT + 40].join(" "));
    overview.replaceChildren();
    for (const { from, to } of links) {
      overview.append(svg("path", { d: connector(points.get(from), points.get(to))[0] }));
    }
    for (const [name, [x, y]] of points) {
      overview.append(svg("rect", { x, y, width: WIDTH, height: HEIGHT, rx: 12,
        class: group.has(name) ? "map-selected" : "" }));
    }
    overview.append(frame);
    viewport();
  }

  function viewport() {
    if (!overview) return;
    frame.setAttribute("x", -tx / scale);
    frame.setAttribute("y", -ty / scale);
    frame.setAttribute("width", element.clientWidth / scale);
    frame.setAttribute("height", element.clientHeight / scale);
  }

  function center(name) {
    const [x,y] = points.get(name);
    scale = Math.max(0.5, Math.min(1, (element.clientWidth - 24) / WIDTH));
    tx = element.clientWidth / 2 - (x + WIDTH / 2) * scale;
    ty = element.clientHeight / 2 - (y + HEIGHT / 2) * scale;
    transform();
    cards.get(name).focus({ preventScroll: true });
  }

  overview?.addEventListener("click", event => {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(overview.getScreenCTM().inverse());
    const distance = ([x,y]) => Math.hypot(p.x - x - WIDTH/2, p.y - y - HEIGHT/2);
    const [name] = [...points].filter(([key]) => key !== END).sort((a,b) => distance(a[1])-distance(b[1]))[0] ?? [];
    if (name) center(name);
  });

  function transform() {
    viewport();
    layer.style.transform = `translate(${tx}px,${ty}px) scale(${scale})`;
    element.style.backgroundPosition = `${tx}px ${ty}px`;
    const dots = Math.max(12, 20 * scale);
    element.style.backgroundSize = dots + "px " + dots + "px";
  }

  function fit() {
    if (!points.size || !element.clientWidth || !element.clientHeight) return;
    const xs = Array.from(points.values(), p => p[0]);
    const ys = Array.from(points.values(), p => p[1]);
    const left = Math.min(...xs), top = Math.min(...ys);
    const width = Math.max(...xs) - left + WIDTH;
    const height = Math.max(...ys) - top + (points.has(END) ? 30 : HEIGHT);
    scale = Math.max(0.05, Math.min(1, (element.clientWidth - 48) / width,
      (element.clientHeight - 72) / height));
    tx = Math.round((element.clientWidth - width * scale) / 2 - left * scale);
    ty = Math.round((element.clientHeight - height * scale) / 2 - top * scale);
    transform();
  }

  function zoom(factor, x = element.clientWidth / 2, y = element.clientHeight / 2) {
    const next = Math.min(2.5, Math.max(0.05, scale * factor));
    tx = x - (x - tx) * next / scale;
    ty = y - (y - ty) * next / scale;
    scale = next;
    transform();
  }

  function draw() {
    drawOverview();
    for (const [name, point] of points) place(cards.get(name), ...point);
    for (const { from, to, path, badge } of links) {
      const [line, x, y] = connector(points.get(from), points.get(to));
      path.setAttribute("d", line);
      if (badge) place(badge, x, y);
    }
  }

  function reveal(name) {
    const [x, y] = points.get(name);
    const inside = (start, length, limit) => start < 8 || start + length > limit - 8
      ? (limit - length) / 2 - start : 0;
    tx += inside(tx + x * scale, WIDTH * scale, element.clientWidth);
    ty += inside(ty + y * scale, HEIGHT * scale, element.clientHeight);
    transform();
  }

  function render(doc, selected, locked, selection = new Set([selected])) {
    group = selection;
    const active = element.getRootNode().activeElement;
    const focused = layer.contains(active) ? active.dataset.name : null;
    const initial = !points.size;
    drag = null;
    readonly = locked;
    ({ points, links } = layout(doc.graph, doc.positions));
    const joins = new Set(Object.values(doc.graph.nodes).map(n => n.join));
    const guarded = new Set(doc.policy.rules.map(rule => rule.target?.split(":")[0]));
    cards.clear();
    layer.replaceChildren(wires);
    wires.replaceChildren(tip);
    for (const link of links) {
      link.path = svg("path", { "marker-end": "url(#" + marker + ")" });
      link.path.dataset.edge = link.from + ":" + link.to;
      wires.append(link.path);
      if (link.label) {
        link.badge = html("span", "flow-route", title(link.label));
        link.badge.title = link.label;
        layer.append(link.badge);
      }
    }
    for (const name of points.keys()) {
      const button = name === END ? html("span", "flow-end", "End") :
        card(name, doc.graph.nodes[name], joins.has(name), guarded.has(name), group.has(name));
      if (links.some(link => link.to === name)) button.classList.add("flow-in");
      const routes = links.filter(link => link.from === name);
      if (routes.length) {
        button.classList.add("flow-out");
        const targets = routes.map(link => link.label ? link.label + " to " + title(link.to) : title(link.to));
        button.setAttribute("aria-description", "Routes to " + targets.join(", "));
      }
      cards.set(name, button);
      layer.append(button);
    }
    if (!cards.size) {
      layer.append(html("p", "flow-empty", "No nodes in this graph"));
      layer.style.transform = "none";
    }
    draw();
    if (initial) fit();
    cards.get(focused)?.focus({ preventScroll: true });
  }

  function target(event) {
    return event.target.closest(".flow-node")?.dataset.name;
  }

  layer.addEventListener("click", event => {
    const name = target(event);
    if (name) select(name, event.shiftKey || event.ctrlKey || event.metaKey);
  });
  layer.addEventListener("focusin", event => {
    const name = target(event);
    if (name) reveal(name);
  });
  function commit(name, positions) {
    move(name, ...positions[name], positions);
  }
  function origins(name) {
    return new Map((group.has(name) ? [...group] : [name]).map(key => [key, points.get(key)]));
  }
  // Clamp the translation once so the group keeps its shape at the boundaries.
  function translate(source, dx, dy) {
    const delta = [dx,dy].map((value, axis) => {
      const positions = Array.from(source.values(), p => p[axis]);
      return Math.max(-Math.min(...positions), Math.min(LIMIT - Math.max(...positions), Math.round(value)));
    });
    for (const [name, [x,y]] of source) points.set(name, [x + delta[0], y + delta[1]]);
    return Object.fromEntries(Array.from(source.keys(), key => [key, points.get(key)]));
  }

  layer.addEventListener("keydown", event => {
    const name = target(event);
    if (readonly || !name || !arrows.has(event.key)) return;
    event.preventDefault();
    const [dx, dy] = arrows.get(event.key);
    const step = event.shiftKey ? 1 : 10;
    commit(name, translate(origins(name), step * dx, step * dy));
  });

  element.addEventListener("pointerdown", event => {
    if (event.button !== 0 || drag) return;
    const name = target(event);
    if (readonly && name) return;
    drag = { name, id: event.pointerId, x: event.clientX, y: event.clientY,
      origin: name ? origins(name) : [tx, ty] };
    (cards.get(name) ?? element).setPointerCapture(event.pointerId);
  });
  element.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 4) return;
    drag.moved = true;

    if (drag.name) {
      drag.result = translate(drag.origin, dx / scale, dy / scale);
      draw();
    } else {
      const [x, y] = drag.origin;
      tx = x + dx;
      ty = y + dy;
      transform();
    }
  });
  function finish(event) {
    if (drag?.id !== event.pointerId) return;
    const { name, moved, origin, result } = drag;
    drag = null;
    if (!name || !moved) return;
    if (event.type === "pointerup") commit(name, result);
    else {
      for (const [key, point] of origin) points.set(key, point);
      draw();
    }
  }
  element.addEventListener("pointerup", finish);
  element.addEventListener("lostpointercapture", finish);
  element.addEventListener("pointercancel", finish);

  element.addEventListener("wheel", event => {
    event.preventDefault();
    const rect = element.getBoundingClientRect();
    zoom(Math.exp(-event.deltaY / 500), event.clientX - rect.left, event.clientY - rect.top);
  }, { passive: false });
  element.addEventListener("dragover", event => {
    if (!readonly) event.preventDefault();
  });
  element.addEventListener("drop", event => {
    event.preventDefault();
    const kind = event.dataTransfer.getData("text/plain");
    if (readonly || !["task", "fork", "condition"].includes(kind)) return;
    const rect = element.getBoundingClientRect();
    drop(kind, coordinate((event.clientX - rect.left - tx) / scale - WIDTH / 2),
      coordinate((event.clientY - rect.top - ty) / scale - HEIGHT / 2));
  });
  new ResizeObserver(fit).observe(element);
  return { render, fit, zoom, center };
}
