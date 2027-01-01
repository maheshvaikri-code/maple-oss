import { createCanvas, layout } from "./canvas.js";
const example = {
  graph: {
    version: 1,
    name: "invoice_review",
    entry: "receive_invoice",
    state: {
      amount: "integer",
      supplier_ok: "boolean",
      duplicate: "boolean",
      route: "string",
    },
    inputs: ["amount"],
    required_stages: ["node.enter"],
    nodes: {
      receive_invoice: {
        fork: ["verify_supplier", "check_duplicate"],
        join: "assess_risk",
      },
      verify_supplier: { writes: ["supplier_ok"] },
      check_duplicate: { writes: ["duplicate"] },
      assess_risk: {
        writes: ["route"],
        select: "route",
        routes: { clear: "issue_payment", flagged: "manual_review" },
      },
      issue_payment: { next: "__end__" },
      manual_review: { next: "__end__" },
    },
  },
  policy: {
    schema: 1,
    tenant: "studio",
    revision: "r1",
    stages: ["node.enter"],
    rules: [
      {
        id: "large_invoice",
        stage: "node.enter",
        target: "issue_payment",
        effect: "require_approval",
        when: { key: "amount", op: "gte", value: 10000 },
      },
      {
        id: "duplicate_invoice",
        stage: "node.enter",
        target: "issue_payment",
        effect: "deny",
        when: { key: "duplicate", op: "eq", value: true },
      },
    ],
  },
  effects: ["issue_payment"],
  positions: {},
};
// One editor state and one undo stack per mounted project or standalone page.
export function mountDesigner(root, transport, extensions = {}) {
  const $ = (id) => root.getElementById(id),
    dialog = root.querySelector("dialog");

  const keys = Object.keys,
    pretty = (v) => JSON.stringify(v, null, 2),
    title = (s) =>
      s.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
  const end = "__end__",
    stages =
      "node.enter node.exit state.commit edge.traverse checkpoint.save fork.start branch.start join.commit run.resume run.recover".split(
        " ",
      );
  let fresh = false,
    doc,
    selected,
    base = 0,
    version = 0,
    read = true,
    busy = false;
  const back = [],
    forward = [];
  function el(tag, text, cls) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (cls) item.className = cls;
    return item;
  }
  function row(...items) {
    const r = el("div", "", "row");
    r.append(...items);
    return r;
  }
  function status(text, error = false) {
    const target = dialog.open ? $("message") : $("status");
    target.textContent = text;
    target.className = error ? "error" : "";
  }
  function action(fn) {
    return async () => {
      if (busy) return;
      try {
        await fn();
      } catch (e) {
        status(e.message, true);
      }
    };
  }
  function button(label, fn, cls) {
    const b = el("button", label, cls);
    b.onclick = action(fn);
    return b;
  }
  function field(parent, label, value, options) {
    const box = el("label", label);
    const input = el(
      Array.isArray(options)
        ? "select"
        : options === "json"
          ? "textarea"
          : "input",
    );
    if (Array.isArray(options))
      for (const option of options)
        input.add(new Option(option || "All", option));
    if (options === "json") {
      input.rows = 6;
      input.spellcheck = false;
    }
    if (options === "check") {
      input.type = "checkbox";
      input.checked = value;
    } else input.value = value;
    box.append(input);
    parent.append(box);
    return input;
  }
  function dismiss() {
    dialog.close();
    // Discard comparison canvases and form state before the next interaction.
    dialog.replaceChildren();
  }
  function modal(name) {
    const heading = el("h2", name);
    heading.id = "heading";
    const message = el("p");
    message.id = "message";
    message.setAttribute("role", "alert");
    dialog.replaceChildren(
      row(
        heading,
        button("Close", dismiss),
      ),
      message,
    );
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector("button").focus();
  }
  const picker = $("graph-picker");
  let catalog = [],
    initialized = false;
  function refreshPicker() {
    if (!picker) return;
    const options = catalog.map(
      ({ id, name }) => new Option(title(name) + " · v" + id, String(id)),
    );
    if (!version)
      options.unshift(
        new Option(doc ? "Current draft" : "No saved graphs", "0"),
      );
    picker.replaceChildren(...options);
    picker.value = String(version);
    picker.disabled = !initialized || busy || !catalog.length;
  }
  if (picker)
    picker.onchange = action(async () => {
      const id = Number(picker.value);
      refreshPicker();
      if (!id || id === version) return;
      if (
        root.host.hasAttribute("data-dirty") &&
        !confirm("Discard this unsaved graph and load another version?")
      )
        return;
      const saved = await api("get", { version: id });
      load(saved.document, id, catalog[0].id);
    });
  async function api(op, data = {}, raw, history) {
    busy = true;
    root.querySelector("main").inert = true;
    root.host?.toggleAttribute(
      "data-opening",
      !initialized && (op === "list" || op === "get"),
    );
    root.host?.setAttribute("aria-busy", "true");
    try {
      if (picker) picker.disabled = true;
      const response = await transport(op, data, raw, history);
      if (op === "list") catalog = response.versions;
      if (op === "save")
        catalog.unshift({
          id: response.version,
          name: data.document.graph.name,
        });
      return response;
    } finally {
      busy = false;
      root.querySelector("main").inert = false;
      root.host?.removeAttribute("aria-busy");
      root.host?.removeAttribute("data-opening");
      refreshPicker();
    }
  }
  let wire = null;
  function finishConnection(name) {
    const { from, key } = wire;
    const node = doc.graph.nodes[from];
    const previous = key === null ? node.next : node.routes[key];
    if (doc.policy.rules.some((r) => r.target === from + ":" + previous))
      return status(
        "Edit the guarded edge in Guardrails before changing its destination.",
        true,
      );
    wire = null;
    if (previous === name) {
      render();
      status("Destination unchanged");
      return;
    }
    edit(
      (d) => {
        const source = d.graph.nodes[from];
        if (key === null) source.next = name;
        else source.routes[key] = name;
      },
      from,
      true,
    );
    focusSelectedNode();
    status("Connected " + from + " → " + name + " · Validate before saving");
  }
  function focusSelectedNode() {
    const current = [...$("canvas").querySelectorAll(".flow-node")].find(
      (n) => n.dataset.name === selected,
    );
    current?.focus({ preventScroll: true });
  }
  function cancelConnection() {
    wire = null;
    render();
    status("Connection cancelled");
    focusSelectedNode();
  }
  if (root.host)
    root.addEventListener("keydown", (event) => {
      if (
        event.key === "Escape" &&
        wire &&
        !root.querySelector("dialog[open]")
      ) {
        event.preventDefault();
        cancelConnection();
      }
    });
  const overview = document.createElementNS(
    "http://www.w3.org/2000/svg",
    "svg",
  );
  overview.setAttribute("class", "graph-overview");
  overview.setAttribute("aria-hidden", "true");
  const jump = el("select");
  jump.setAttribute("aria-label", "Center on node");
  jump.onchange = () => {
    canvas.center(jump.value);
    jump.value = "";
  };
  let group = new Set(),
    clipboard,
    multi = false;
  const canvas = createCanvas($("canvas"), {
    overview,
    select(name, extend) {
      if (wire) return finishConnection(name);
      if ((extend || multi) && !read) {
        if (group.has(name) && group.size > 1) group.delete(name);
        else group.add(name);
        selected = group.has(name) ? name : group.values().next().value;
      } else selected = name;
      render((extend || multi) && !read);
    },
    move(name, _x, _y, positions) {
      edit(
        (d) => {
          for (const [key, point] of Object.entries(positions))
            d.positions[key] = point;
        },
        name,
        false,
        group.has(name),
      );
    },
    drop: (kind, x, y) => insert(kind, [x, y]),
  });
  function align(axis) {
    const { points } = layout(doc.graph, doc.positions);
    edit(
      (d) => {
        const occupied = [];
        const spacing = axis ? 240 : 96;
        for (const name of group) {
          const position = points.get(name);
          const overlaps = () =>
            occupied.some((p) => Math.abs(position[1 - axis] - p) < spacing);
          while (overlaps() && position[1 - axis] <= 5000)
            position[1 - axis] += spacing;
          if (position[1 - axis] > 5000)
            throw Error(
              "Move the selection away from the canvas edge and retry.",
            );
          occupied.push(position[1 - axis]);
          position[axis] = points.get(selected)[axis];
          d.positions[name] = position;
        }
      },
      selected,
      false,
      true,
    );
  }
  function copyNodes() {
    clipboard = { source: doc, names: [...group], offset: 0 };
    $("paste-nodes").disabled = false;
    status("Copied " + group.size + " nodes in this graph");
  }
  function pasteNodes() {
    if (!clipboard) return;
    const { source, names } = clipboard;
    const protections = (snapshot) =>
      pretty({
        ...snapshot.policy,
        rules: snapshot.policy.rules.filter(
          (rule) => !rule.target || names.includes(rule.target.split(":")[0]),
        ),
        effects: names.filter((name) => snapshot.effects.includes(name)),
      });
    if (protections(source) !== protections(doc))
      throw Error("Guardrails or effects changed. Copy the selection again.");
    const used = new Set(keys(doc.graph.nodes));
    if (used.size + names.length > 64)
      throw Error("Paste would exceed 64 nodes.");
    function reserve(name, taken) {
      let id,
        i = 1;
      do {
        id = name.slice(0, 50) + "_copy" + i++;
      } while (taken.has(id));
      taken.add(id);
      return id;
    }
    const ids = new Map(names.map((name) => [name, reserve(name, used)]));
    const remap = (name) => ids.get(name) ?? name;
    const { points } = layout(source.graph, source.positions);
    const offset = 96 * ++clipboard.offset;
    edit(
      (d) => {
        for (const [name, id] of ids) {
          const node = structuredClone(source.graph.nodes[name]);
          if (node.next) node.next = remap(node.next);
          if (node.fork) {
            node.fork = node.fork.map(remap);
            node.join = remap(node.join);
          }
          if (node.routes)
            for (const k of keys(node.routes))
              node.routes[k] = remap(node.routes[k]);
          d.graph.nodes[id] = node;
          const [x, y] = points.get(name);
          d.positions[id] = [
            Math.min(5000, x + offset),
            Math.min(5000, y + offset),
          ];
          if (source.effects.includes(name)) d.effects.push(id);
        }
        const taken = new Set(d.policy.rules.map((r) => r.id));
        for (const rule of source.policy.rules) {
          if (!ids.has(rule.target?.split(":")[0])) continue;
          d.policy.rules.push({
            ...structuredClone(rule),
            id: reserve(rule.id, taken),
            target: rule.target.split(":").map(remap).join(":"),
          });
        }
        group = new Set(ids.values());
      },
      ids.values().next().value,
      true,
      true,
    );
    status("Pasted " + names.length + " nodes. Connect them, then validate.");
  }
  $("canvas").addEventListener("keydown", (event) => {
    if (read || busy || wire || !(event.ctrlKey || event.metaKey)) return;
    const key = event.key.toLowerCase();
    if (key !== "c" && key !== "v") return;
    event.preventDefault();
    action(key === "c" ? copyNodes : pasteNodes)();
  });
  function remember(stack) {
    if (stack.length >= 40) stack.shift();
    stack.push({ doc, selected, version });
  }
  function travel(from, to) {
    if (!from.length) return;
    wire = null;
    remember(to);
    ({ doc, selected, version } = from.pop());
    render();
    status("History updated");
  }
  function edit(fn, name = selected, fit = false, preserve = false) {
    if (read || busy) return;
    let copy = structuredClone(doc);
    copy = fn(copy) ?? copy;
    wire = null;
    remember(back);
    forward.length = 0;
    doc = copy;
    selected = name;
    version = 0;
    dialog.close();
    render(preserve);
    if (fit) canvas.fit();
    status("Validate before saving");
  }
  function load(document, id, latest) {
    wire = null;
    clipboard = null;
    multi = false;
    fresh = false;
    doc = document;
    library();
    $("in").disabled = $("out").disabled = $("fit").disabled = false;
    version = id;
    base = latest;
    selected = Object.hasOwn(doc.graph.nodes, "issue_payment")
      ? "issue_payment"
      : doc.graph.entry;
    back.length = forward.length = 0;
    dialog.close();
    render();
    canvas.fit();
    status(id ? "Version loaded" : "Synthetic example");
  }
  function render(preserve = false) {
    if (!preserve) group = new Set([selected]);
    jump.replaceChildren(
      new Option("Center on…", ""),
      ...keys(doc.graph.nodes).map((name) => new Option(name, name)),
    );
    jump.options[0].disabled = true;
    refreshPicker();
    root.host?.toggleAttribute(
      "data-dirty",
      !read && !version && (back.length > 0 || !!base || !!fresh),
    );
    if ($("compose")) $("compose").disabled = read;

    $("name").textContent = title(doc.graph.name);
    $("version").textContent = version ? "v" + version : "Draft";
    $("save").disabled = read || (version === base && !!base);
    $("validate").disabled = read;
    $("simulate").disabled = read || !version;
    $("undo").disabled = !back.length;
    $("redo").disabled = !forward.length;
    $("layout").disabled = read;
    canvas.render(doc, selected, read || !!wire, group);
    inspect();
    root.host?.dispatchEvent(new CustomEvent("graph-render"));
  }
  function library() {
    const l = $("library");
    l.replaceChildren(el("h2", read ? "Review" : "Node library"));
    if (!read) {
      l.append(el("p", "Click or drag to insert after the selected task."));
      for (const [kind, label, description, path] of [
        ["task", "Task", "Run one step", "M4 4h16v16H4z M8 9h8 M8 14h5"],
        ["condition", "Condition", "Route by state", "M12 2 22 12 12 22 2 12Z"],
        [
          "fork",
          "Parallel",
          "Fork and join",
          "M12 3v7M5 20V10h14v10M2 17l3 3 3-3M16 17l3 3 3-3",
        ],
      ]) {
        const b = button("", () => insert(kind), "tile");
        const svg = document.createElementNS(
          "http://www.w3.org/2000/svg",
          "svg",
        );
        svg.setAttribute("viewBox", "0 0 24 24");
        const line = document.createElementNS(svg.namespaceURI, "path");
        line.setAttribute("d", path);
        line.setAttribute("stroke", "currentColor");
        line.setAttribute("stroke-width", "1.8");
        line.setAttribute("fill", "none");
        svg.append(line);
        const span = el("span", label);
        span.append(el("small", description));
        b.append(svg, span);
        b.draggable = true;
        b.ondragstart = (e) => e.dataTransfer.setData("text/plain", kind);
        l.append(b);
      }
    }
    l.append(
      el("hr"),
      el("h3", "Workflow"),
      button("State & settings", settings),
      button("Guardrails", rules),
      button("Graph JSON", source),
      el("hr"),
      el("h3", "Navigation"),
      overview,
      jump,
      el(
        "p",
        "Drag the background to pan. Tab to a node and press Enter to inspect it." +
          (read
            ? ""
            : " Shift-click to select more. Arrow keys move the selection."),
      ),
    );
  }
  function insert(kind, position) {
    const node = doc.graph.nodes[selected];
    if (!node.next)
      return status("Select a task with a next step first.", true);
    const count = kind === "fork" ? 4 : 1;
    if (keys(doc.graph.nodes).length + count > 64)
      return status("Limit of 64 nodes reached.", true);
    let id,
      i = 1;
    do {
      id = kind + "_" + i++;
    } while (
      [...keys(doc.graph.nodes), ...keys(doc.graph.state)].some((k) =>
        k.startsWith(id),
      )
    );
    edit(
      (d) => {
        const n = d.graph.nodes,
          next = n[selected].next;
        n[selected].next = id;
        if (kind === "fork") {
          const fork = [id + "_a", id + "_b"],
            join = id + "_join";
          n[id] = { fork, join };
          for (const child of fork) n[child] = {};
          n[join] = { next };
        } else if (kind === "condition") {
          const key = id + "_route";
          d.graph.state[key] = "string";
          n[id] = {
            writes: [key],
            select: key,
            routes: { yes: next, no: end },
          };
        } else n[id] = { next };
        if (position) d.positions[id] = position;
      },
      id,
      true,
    );
  }
  function inspect() {
    const box = $("panel"),
      n = doc.graph.nodes[selected];
    const type = n.routes
      ? "Condition"
      : n.fork
        ? "Parallel"
        : n.next
          ? "Task"
          : "Branch";
    box.replaceChildren(
      el("h3", type + " inspector"),
      el("p", selected),
      row(el("h2", title(selected)), button(read ? "View" : "Edit", nodeForm)),
      el("hr"),
      el("h3", "Routing"),
    );
    if (!read && !wire) {
      const controls = el("div", "", "selection-tools");
      const toggle = button("Multi-select", () => {
        multi = !multi;
        toggle.setAttribute("aria-pressed", String(multi));
      });
      toggle.setAttribute("aria-pressed", String(multi));
      const paste = button("Paste", pasteNodes);
      paste.id = "paste-nodes";
      paste.disabled = !clipboard;
      controls.append(toggle, button("Copy", copyNodes), paste);
      if (group.size > 1)
        controls.append(
          el("output", group.size + " selected"),
          button("Align left", () => align(0)),
          button("Align top", () => align(1)),
          button("Clear group", () => {
            multi = false;
            render();
            focusSelectedNode();
          }),
        );
      box.querySelector("hr").before(controls);
    }
    if (n.next) box.append(el("p", "Next → " + title(n.next)));
    else if (n.fork)
      box.append(
        el("p", n.fork.join(" + ")),
        el("p", "Join → " + title(n.join)),
      );
    else if (n.routes)
      for (const [k, v] of Object.entries(n.routes))
        box.append(el("p", k + " → " + title(v)));
    else box.append(el("p", "Returns to the parallel join"));
    if (root.host && !read && (n.next || n.routes)) {
      if (wire) {
        box.append(
          el("p", "Select the destination on the canvas, or connect to End."),
          button("Connect to End", () => finishConnection(end)),
          button("Cancel connection", cancelConnection),
        );
      } else {
        for (const key of n.next ? [null] : keys(n.routes)) {
          box.append(
            button(
              key === null ? "Connect to…" : "Connect " + key + "…",
              () => {
                wire = { from: selected, key };
                render();
                status("Choose a destination · Escape cancels");
                focusSelectedNode();
              },
            ),
          );
        }
      }
    }
    if (n.writes?.length)
      box.append(el("p", "Writes · " + n.writes.join(", ")));
    if (doc.effects.includes(selected))
      box.append(el("p", "Effect declared · Simulation only"));
    box.append(
      el("hr"),
      row(
        el("h3", "Guardrails"),
        ...(read ? [] : [button("+ Add", () => ruleForm())]),
      ),
    );
    showRules(box, true);
  }
  function showRules(box, filter) {
    let count = 0;
    doc.policy.rules.forEach((rule, index) => {
      if (filter && rule.target && !rule.target.split(":").includes(selected))
        return;
      count++;
      const b = button(title(rule.id), () => ruleForm(index), "rule");
      const w = rule.when;
      b.prepend(
        el("b", rule.effect === "deny" ? "◆  Deny" : "◇  Require approval"),
      );
      b.append(
        el("small", rule.stage + " · " + (rule.target || "All")),
        el(
          "small",
          w
            ? w.key + " " + { eq: "=", gte: "≥", gt: ">" }[w.op] + " " + w.value
            : "Always",
        ),
      );
      box.append(b);
    });
    if (!count) box.append(el("p", "No rules for this node."));
  }
  function rules() {
    modal("Workflow guardrails");
    showRules(dialog, false);
    if (!read) dialog.append(button("+ Add rule", () => ruleForm()));
  }
  function list(input) {
    return input.value
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
  }
  function apply(fn) {
    if (read)
      dialog
        .querySelectorAll("input,textarea,select")
        .forEach((e) => (e.disabled = true));
    else dialog.append(button("Apply changes", fn, "primary"));
  }
  function settings() {
    modal("State & settings");
    const g = doc.graph;
    const name = field(dialog, "Workflow ID", g.name),
      entry = field(dialog, "Entry", g.entry, keys(g.nodes));
    const state = field(
      dialog,
      "State schema · integer, number, boolean or string",
      pretty(g.state),
      "json",
    );
    const inputs = field(
      dialog,
      "Inputs · comma separated",
      g.inputs.join(", "),
    );
    const limit = field(
      dialog,
      "Step limit · required for cycles",
      g.max_steps ?? "",
    );
    const required = field(
      dialog,
      "Required stages · comma separated",
      (g.required_stages ?? []).join(", "),
    );
    apply(() =>
      edit((d) => {
        const schema = JSON.parse(state.value);
        if (!schema || Array.isArray(schema) || typeof schema !== "object")
          throw Error("Supply a state object.");
        checkName(name.value);
        Object.assign(d.graph, {
          name: name.value,
          entry: entry.value,
          state: schema,
          inputs: list(inputs),
          required_stages: list(required),
        });
        if (limit.value) d.graph.max_steps = Number(limit.value);
        else delete d.graph.max_steps;
      }),
    );
  }
  function checkName(id) {
    if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$/.test(id))
      throw Error(
        "Use 1–63 letters, numbers, dots, dashes or underscores, starting with a letter or number.",
      );
  }
  function redirect(g, from, to) {
    const mapped = (x) => (x === from ? to : x);
    g.entry = mapped(g.entry);
    for (const n of Object.values(g.nodes)) {
      if (n.next) n.next = mapped(n.next);
      if (n.fork) {
        n.fork = n.fork.map(mapped);
        n.join = mapped(n.join);
      }
      if (n.routes)
        for (const key of keys(n.routes)) n.routes[key] = mapped(n.routes[key]);
    }
    return mapped;
  }
  function nodeForm() {
    modal("Node properties");
    const nodes = doc.graph.nodes,
      n = nodes[selected],
      choices = [...keys(nodes), end];
    const id = field(dialog, "Node ID", selected),
      writes = field(
        dialog,
        "Writes · comma separated",
        (n.writes ?? []).join(", "),
      );
    const effect = field(
      dialog,
      "Declare effect",
      doc.effects.includes(selected),
      "check",
    );
    const next = n.next && field(dialog, "Next step", n.next, choices);
    const fork =
      n.fork && field(dialog, "Branches · comma separated", n.fork.join(", "));
    const join = n.fork && field(dialog, "Join", n.join, keys(nodes));
    const selector = n.routes && field(dialog, "Selector key", n.select);
    const routes = [];
    if (n.routes) {
      const add = (key, target) =>
        routes.push([
          field(dialog, "Route label · clear to remove", key),
          field(dialog, "Destination", target, choices),
        ]);
      for (const pair of Object.entries(n.routes)) add(...pair);
      if (!read) add("", end);
    }
    apply(() =>
      edit((d) => {
        const name = id.value;
        checkName(name);
        const g = d.graph,
          node = g.nodes[selected];
        if (name !== selected && Object.hasOwn(g.nodes, name))
          throw Error("ID already in use.");
        node.writes = list(writes);
        if (next) node.next = next.value;
        if (fork) {
          node.fork = list(fork);
          node.join = join.value;
          if (
            !node.fork.length ||
            node.fork.some((x) => !Object.hasOwn(g.nodes, x))
          )
            throw Error("Choose existing branches.");
        }
        if (selector) {
          node.select = selector.value;
          const values = routes
            .filter(([k]) => k.value)
            .map(([k, v]) => [k.value, v.value]);
          node.routes = Object.fromEntries(values);
          if (!values.length || keys(node.routes).length !== values.length)
            throw Error("Supply unique routes.");
        }
        if (selected !== name) {
          g.nodes[name] = node;
          delete g.nodes[selected];
          if (Object.hasOwn(d.positions, selected)) {
            d.positions[name] = d.positions[selected];
            delete d.positions[selected];
          }
          const map = redirect(g, selected, name);
          for (const rule of d.policy.rules)
            if (rule.target)
              rule.target = rule.target.split(":").map(map).join(":");
        }
        d.effects = d.effects.filter((x) => x !== selected);
        if (effect.checked) d.effects.push(name);
      }, id.value),
    );
    if (
      !read &&
      next &&
      n.next !== selected &&
      selected !== doc.graph.entry &&
      !doc.policy.rules.some((r) => r.target?.split(":").includes(selected)) &&
      !doc.effects.includes(selected)
    ) {
      dialog.append(
        button(
          "Remove task",
          () =>
            edit(
              (d) => {
                redirect(d.graph, selected, n.next);
                delete d.graph.nodes[selected];
                delete d.positions[selected];
              },
              doc.graph.entry,
              true,
            ),
          "danger",
        ),
      );
    }
  }
  function ruleForm(index) {
    modal("Guardrail");
    const rule = doc.policy.rules[index] ?? {
      id: "",
      stage: "node.enter",
      effect: "deny",
      target: selected,
    };
    const id = field(dialog, "Rule ID", rule.id),
      stage = field(dialog, "Stage", rule.stage, stages);
    const nodes = keys(doc.graph.nodes),
      edges = layout(doc.graph, {}).links.map((l) => l.from + ":" + l.to);
    const target = field(dialog, "Target", rule.target ?? "", [
      ...new Set(["", ...nodes, ...edges, rule.target ?? ""]),
    ]);
    const effect = field(dialog, "Effect", rule.effect, [
      "deny",
      "require_approval",
    ]);
    dialog.append(
      el(
        "small",
        "Approval needs a specific sequential node at node.enter. Leave the condition key blank for an unconditional rule.",
      ),
    );
    const schema = {
      ...doc.graph.state,
      step_count: "integer",
      visit_count: "integer",
      retry_count: "integer",
    };
    const key = field(dialog, "Condition key", rule.when?.key ?? "", [
      "",
      ...new Set([...keys(schema), ...(rule.when ? [rule.when.key] : [])]),
    ]);
    const op = field(dialog, "Operator", rule.when?.op ?? "eq", [
      "eq",
      "gt",
      "gte",
    ]);
    const value = field(dialog, "Value", rule.when?.value ?? "");
    function change(replacement) {
      edit((d) => {
        const p = d.policy;
        if (replacement) p.rules[index ?? p.rules.length] = replacement;
        else p.rules.splice(index, 1);
        p.stages = [...new Set(p.rules.map((r) => r.stage))];
      });
    }
    apply(() => {
      const replacement = {
        id: id.value,
        stage: stage.value,
        effect: effect.value,
      };
      if (!id.value) throw Error("Enter a rule ID.");
      if (target.value) replacement.target = target.value;
      if (key.value) {
        if (!Object.hasOwn(schema, key.value))
          throw Error(
            "Missing state key. Restore it or explicitly choose another condition.",
          );
        const v =
          schema[key.value] === "string"
            ? value.value
            : JSON.parse(value.value);
        if (!["string", "boolean", "number"].includes(typeof v))
          throw Error("Use a scalar value.");
        replacement.when = { key: key.value, op: op.value, value: v };
      }
      change(replacement);
    });
    if (!read && index !== undefined && doc.policy.rules.length > 1)
      dialog.append(button("Remove rule", () => change(null), "danger"));
  }
  function source() {
    modal("Graph JSON");
    const raw = field(
      dialog,
      "Full definition · synthetic data only",
      pretty(doc),
      "json",
    );
    raw.rows = 18;
    raw.readOnly = read;
    if (!read)
      dialog.append(
        button(
          "Validate and import",
          async () => {
            const next = JSON.parse(raw.value);
            await api(
              "validate",
              {},
              '{"op":"validate","document":' + raw.value + "}",
            );
            edit(() => next, next.graph.entry, true);
          },
          "primary",
        ),
      );
  }
  function compareMaps(result, versions, documents) {
    const pair = el("div", "", "version-pair");
    const description = el(
      "output",
      "Select a node to inspect its definition.",
    );
    result.append(pair, description);
    documents.forEach((current, i) => {
      const other = documents[1 - i];
      const column = el("div");
      const map = el("div", "", "version-map");
      map.id = "version-map-" + i;
      const canvas = createCanvas(map, {
        select(name) {
          description.textContent =
            "v" +
            versions[i] +
            " · " +
            name +
            " · " +
            JSON.stringify(current.graph.nodes[name]);
        },
      });
      column.append(
        el("h3", "v" + versions[i] + " · " + title(current.graph.name)),
        map,
      );
      pair.append(column);
      canvas.render(current, null, true);
      const changes = [];
      for (const card of map.querySelectorAll(".flow-node")) {
        const name = card.dataset.name;
        const definition = (d) =>
          pretty([
            d.graph.nodes[name],
            d.positions[name],
            d.effects.includes(name),
            d.policy.rules.filter(
              (rule) => rule.target?.split(":")[0] === name,
            ),
          ]);
        const change = !Object.hasOwn(other.graph.nodes, name)
          ? i
            ? "Added"
            : "Removed"
          : definition(current) !== definition(other)
            ? "Changed"
            : "";
        if (!change) continue;
        card.dataset.change = change;
        card.querySelector(".flow-copy span").textContent = change;
        changes.push(change + " · " + name);
      }
      column.append(
        row(
          button("−", () => canvas.zoom(1 / 1.2)),
          button("Fit", canvas.fit),
          button("+", () => canvas.zoom(1.2)),
        ),
        el("p", changes.join(", ") || "No node changes"),
      );
    });
  }
  async function versions() {
    const { versions } = await api("list", {}, undefined, "Versions");
    modal("Versions");
    if (!versions.length) {
      dialog.append(el("p", "No saved versions yet."));
      return;
    }
    const ids = versions.map((v) => v.id);
    if (ids.length > 1) {
      const left = field(dialog, "From version", ids[1], ids),
        right = field(dialog, "To version", ids[0], ids);
      const result = el("div");
      result.setAttribute("aria-live", "polite");
      left.onchange = right.onchange = () => result.replaceChildren();
      dialog.append(
        button("Compare", async () => {
          $("message").textContent = "";
          const ids = [+left.value, +right.value];
          result.replaceChildren(el("p", "Comparing versions…"));
          left.disabled = right.disabled = true;
          try {
            const { changes } = await api("diff", {
              left: ids[0],
              right: ids[1],
            });
            const documents = [];
            for (const version of ids)
              documents.push((await api("get", { version })).document);
            result.replaceChildren(el("p", changes.length + " changes"));
            compareMaps(result, ids, documents);
            for (const c of changes)
              result.append(
                el(
                  "pre",
                  c.path + "\n− " + pretty(c.before) + "\n+ " + pretty(c.after),
                ),
              );
          } catch (error) {
            result.replaceChildren();
            throw error;
          } finally {
            left.disabled = right.disabled = false;
          }
        }),
        result,
      );
    }
    for (const v of versions)
      dialog.append(
        button("Load v" + v.id + " · " + title(v.name), async () => {
          if (
            doc &&
            !version &&
            !confirm("Discard this unsaved draft and open the saved version?")
          )
            return;
          const saved = await api("get", { version: v.id });
          load(saved.document, v.id, ids[0]);
        }),
      );
  }
  function report(result) {
    modal("Run " + result.id + " · " + result.status);
    if (extensions.coverage)
      dialog.append(
        button("View path coverage", async () => {
          const pinned = await api("get", { version: result.version });
          modal("Coverage · Run " + result.id + " · v" + result.version);
          dialog.append(button("Back to run", () => report(result)));
          extensions.coverage(dialog, pinned.document, result);
        }),
      );
    if (extensions.compareRuns) {
      dialog.append(
        button("Compare runs", async () => {
          const { runs } = await api("list");
          modal("Compare runs · v" + result.version);
          dialog.append(button("Back to run", () => report(result)));
          const peers = runs.filter(
            (run) => run.id !== result.id && run.version === result.version,
          );
          if (!peers.length) {
            dialog.append(
              el("p", "Simulate this version again to compare path coverage."),
            );
            return;
          }
          const choice = field(
            dialog,
            "Compare run " + result.id + " with",
            peers[0].id,
            peers.map((r) => r.id),
          );
          const area = el("section");
          area.setAttribute("aria-live", "polite");
          dialog.append(
            button("Compare coverage", async () => {
              const id = +choice.value;
              const other = await api("run", { id });
              if (+choice.value !== id) return;
              area.replaceChildren();
              extensions.compareRuns(area, result, other);
            }),
            area,
          );
        }),
      );
      if (!read)
        dialog.append(
          button("Edit a copy of v" + result.version, async () => {
            if (
              root.host.hasAttribute("data-dirty") &&
              !confirm("Discard unsaved graph edits?")
            )
              return;
            const { versions } = await api("list");
            const { document } = await api("get", { version: result.version });
            load(document, 0, versions[0].id);
            status(
              "Draft from run " + result.id + " · Simulation starts at entry",
            );
          }),
        );
    }
    dialog.append(
      button("Inspect pinned version " + result.version, async () => {
        const saved = await api("get", { version: result.version });
        modal("Run " + result.id + " · Version " + result.version);
        dialog.append(
          button("Back to run", () => report(result)),
          el("pre", pretty(saved.document)),
        );
      }),
      el("p", result.approvals + " synthetic approvals"),
    );
    for (const k of ["attempted", "covered", "missing", "blocked"])
      dialog.append(el("h3", k), el("p", result[k].join(", ") || "None"));
    dialog.append(el("h3", "Decision timeline"));
    const timeline = el("ol");
    for (const d of result.decisions)
      timeline.append(el("li", [d.stage, d.effect, d.reason].join(" · ")));
    dialog.append(timeline);
  }
  function samples(g) {
    function value(k) {
      if (k === "amount" && g.state[k] === "integer") return 12500;
      if (g.state[k] === "boolean") return k === "supplier_ok";
      return g.state[k] === "string" ? "sample" : 0;
    }
    const values = (names) =>
      Object.fromEntries(names.map((k) => [k, value(k)]));
    const fixtures = Object.create(null);
    for (const [id, n] of Object.entries(g.nodes))
      if (n.writes?.length) {
        fixtures[id] = values(n.writes);
        if (n.select) fixtures[id][n.select] = keys(n.routes)[0];
      }
    return { inputs: values(g.inputs), outputs: fixtures };
  }
  function simulate() {
    modal("Simulate v" + version);
    const g = doc.graph;
    const { inputs: defaults, outputs: fixtures } = samples(g);
    dialog.append(
      el(
        "p",
        "Synthetic data only. No live tools or payments. Fixture values are excluded from run history.",
      ),
    );
    let collect;
    if (extensions.fixtures)
      collect = extensions.fixtures(dialog, g, defaults, fixtures);
    else {
      const inputs = field(dialog, "Inputs", pretty(defaults), "json");
      inputs.rows = 3;
      const outputs = field(dialog, "Node outputs", pretty(fixtures), "json");
      collect = () => ({
        inputs: JSON.parse(inputs.value),
        outputs: JSON.parse(outputs.value),
      });
    }
    const approve = field(dialog, "Grant synthetic approvals", false, "check");
    approve.id = "approve";
    const fault = field(dialog, "Fault", "None", [
      "None",
      "outage",
      "revoked",
      ...keys(g.nodes).map((k) => "node_error:" + k),
    ]);
    dialog.append(
      button(
        "Run simulation",
        async () => {
          report(
            await api("simulate", {
              version,
              ...collect(),
              approve: approve.checked,
              fault: fault.value === "None" ? null : fault.value,
            }),
          );
        },
        "primary",
      ),
    );
  }
  dialog.oncancel = (e) => {
    e.preventDefault();
    if (!busy) dismiss();
  };
  $("versions").onclick = action(versions);
  $("runs").onclick = action(async () => {
    const { runs } = await api("list", {}, undefined, "Runs");
    modal("Runs");
    if (!runs.length) dialog.append(el("p", "No simulations yet."));
    for (const r of runs)
      dialog.append(
        button(
          "Run " + r.id + " · v" + r.version + " · " + r.status,
          async () => report(await api("run", { id: r.id })),
        ),
      );
  });
  $("undo").onclick = action(() => travel(back, forward));
  $("redo").onclick = action(() => travel(forward, back));
  $("layout").onclick = action(() =>
    edit(
      (d) => {
        d.positions = {};
      },
      selected,
      true,
    ),
  );
  $("fit").onclick = () => canvas.fit();
  $("in").onclick = () => canvas.zoom(1.2);
  $("out").onclick = () => canvas.zoom(1 / 1.2);
  $("validate").onclick = action(async () => {
    await api("validate", { document: doc });
    status("Graph and policy valid");
  });
  $("save").onclick = action(async () => {
    const saved = await api("save", { base, document: doc });
    base = version = saved.version;
    render();
    status("Saved v" + version);
  });
  $("simulate").onclick = action(simulate);
  const start = action(async () => {
    const data = await api("list");
    read = data.role === "auditor";
    $("role").textContent = root.host
      ? read
        ? "Reviewer · Read only"
        : "Author · Offline"
      : data.role;
    if (data.versions.length) {
      const id = data.versions[0].id;
      load((await api("get", { version: id })).document, id, id);
    } else if (!read) load(structuredClone(example), 0, 0);
    else
      status("No saved versions yet. Check Versions after the editor saves.");

    if ($("new-graph")) {
      $("new-graph").hidden = read;
      $("compose").hidden = read;
      $("new-graph").disabled = read;
      $("new-graph").onclick = action(() => {
        modal("New graph");
        const name = field(dialog, "Graph name", "my_workflow");
        const template = field(dialog, "Starting point", "Guarded task", [
          "Guarded task",
          "Invoice review",
        ]);
        dialog.append(
          el(
            "p",
            "Start a new draft in this project’s version history. Unsaved edits will be discarded.",
          ),
          button(
            "Create draft",
            () => {
              const next =
                template.value === "Guarded task"
                  ? extensions.starter()
                  : structuredClone(example);
              next.graph.name = name.value.trim();
              if (!/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$/.test(next.graph.name))
                throw Error(
                  "Use 1–63 letters, digits, dots, hyphens or underscores. Start with a letter or digit.",
                );
              load(next, 0, base);
              fresh = true;
              render();
              status("New draft · Validate before saving");
            },
            "primary",
          ),
        );
      });
    }
    $("versions").disabled = $("runs").disabled = false;
    if (extensions.threads) {
      $("threads").disabled = false;
      $("threads").onclick = action(() =>
        extensions.threads({
          root,
          transport,
          version,
          doc,
          read,
          samples,
          fixtures: extensions.fixtures,
        }),
      );
    }
    if (!read && extensions.composer)
      extensions.composer({
        root,
        api,
        getDocument: () => doc,
        selection: () => selected,
        readOnly: () => read,
        edit: (next, name) => edit(() => next, name, true),
      });
    extensions.advanced?.({
      root,
      readOnly: read,
      getDocument: () => doc,
      selection: () => selected,
      version: () => version,
      base: () => base,
      reloadVersion: async id => {
        const {versions} = await api("list");
        const saved = await api("get", {version:id});
        load(saved.document,id,versions[0].id);
        root.host.dispatchEvent(new CustomEvent("graph-saved",{detail:id,bubbles:true}));
      },
      edit: (next, name) => edit(() => next, name, true),
    });
    initialized = true;
    refreshPicker();
    if ($("retry-graph")) $("retry-graph").hidden = true;
  });
  if ($("retry-graph")) $("retry-graph").onclick = start;
  return start();
}

if (document.querySelector('script[src="/app.js"]')) {
  const token = new URLSearchParams(location.hash.slice(1)).get("token");
  history.replaceState(null, "", "/");
  mountDesigner(document, async (op, data, raw) => {
    if (!token) throw Error("Open a private session link from the terminal.");
    const r = await fetch("/api", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/json",
      },
      body: raw ?? JSON.stringify({ op, ...data }),
    });
    const body = await r.json();
    if (!r.ok) throw Error(body.error);
    return body;
  });
}
