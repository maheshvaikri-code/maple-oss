import { mountDesigner } from "/designer/app.js";
import { createCanvas } from "/designer/canvas.js";
import { threads } from "./graph-threads.js";
import { mountComposer } from "./graph-compose.js";

// Fixed DOM only. Labels, rules and graph inputs are rendered by the editor
// with textContent or value, never interpreted as markup.
const template = `
<header>
  <h2><select id="graph-picker" aria-label="Open graph version" disabled><option>Project graphs</option></select></h2>
  <nav aria-label="Graph documents">
    <button id="new-graph" hidden disabled>New graph</button>
    <button id="compose" hidden disabled>Compose</button>
    <button id="versions" disabled>Versions</button>
    <button id="runs" disabled>Runs</button>
    <button id="threads" disabled>Threads</button>
  </nav>
  <span id="role"></span>
  <button class="primary" id="save" disabled>Save version</button>
</header>
<section class="bar" aria-label="Workflow actions">
  <b id="name">Project graphs</b><span id="version"></span>
  <button id="undo" disabled aria-label="Undo" title="Undo">↶</button>
  <button id="redo" disabled aria-label="Redo" title="Redo">↷</button>
  <output id="status">Loading versions…</output>
  <button id="retry-graph">Reload designer</button>
  <small id="graph-meter"></small>
  <button id="validate" disabled>Validate</button>
  <button id="simulate" disabled>Simulate</button>
</section>
<main>
  <aside id="library" aria-label="Workflow tools"></aside>
  <section class="board" aria-label="Workflow canvas">
    <div id="canvas" class="canvas"></div>
    <div class="tools">
      <button id="out" disabled aria-label="Zoom out">−</button>
      <button id="fit" disabled>Fit</button>
      <button id="in" disabled aria-label="Zoom in">+</button>
      <button id="layout" disabled>Auto layout</button>
    </div>
  </section>
  <aside id="panel" aria-label="Inspector"></aside>
</main>
<dialog aria-labelledby="heading"></dialog>
<dialog id="compose-dialog"></dialog>`;

function starter() {
  return {
    graph: {
      version: 1,
      name: "my_workflow",
      entry: "start",
      state: { amount: "integer" },
      inputs: ["amount"],
      required_stages: ["node.enter"],
      nodes: { start: { next: "review" }, review: { next: "__end__" } },
    },
    policy: {
      schema: 1,
      tenant: "studio",
      revision: "r1",
      stages: ["node.enter"],
      rules: [
        {
          id: "review_gate",
          stage: "node.enter",
          effect: "require_approval",
          target: "review",
        },
      ],
    },
    effects: ["review"],
    positions: {},
  };
}

function fixtures(dialog, graph, inputs, outputs, simulation = true) {
  const reads = [];
  function group(label, row, node) {
    const box = document.createElement("fieldset");
    if (node) box.dataset.task = label.slice("Output · ".length);
    const legend = document.createElement("legend");
    legend.textContent = label;
    box.append(legend);
    for (const [name, value] of Object.entries(row)) {
      const type = graph.state[name],
        routes = node?.select === name ? Object.keys(node.routes) : null;
      const wrap = document.createElement("label");
      wrap.textContent = name + " · " + type;
      const control = document.createElement(
        routes || type === "boolean" ? "select" : "input",
      );
      if (routes || type === "boolean") {
        for (const option of routes ?? ["true", "false"])
          control.add(new Option(option, option));
      } else if (type === "string") {
        control.maxLength = 4096;
      } else {
        control.type = "number";
        control.step = type === "integer" ? "1" : "any";
        control.required = true;
      }
      control.value = String(value);
      wrap.append(control);
      box.append(wrap);
      reads.push(() => {
        if (box.hidden) return;
        if (!control.reportValidity()) throw Error("Check " + name + ".");
        if (type === "integer" && !Number.isSafeInteger(control.valueAsNumber))
          throw Error("Supply a safe integer for " + name + ".");
        row[name] =
          type === "string"
            ? control.value
            : type === "boolean"
              ? control.value === "true"
              : control.valueAsNumber;
      });
    }
    if (Object.keys(row).length) dialog.append(box);
  }
  group("Graph inputs", inputs);
  for (const [id, row] of Object.entries(outputs))
    group("Output · " + id, row, graph.nodes[id]);
  const notice = document.createElement("p");
  notice.textContent =
    "Each attempt uses one project unit, including a rejected fixture. Synthetic approval applies only to this run.";
  if (simulation) dialog.append(notice);
  return () => {
    for (const read of reads) read();
    return { inputs, outputs };
  };
}

function checkpoints(map, report, controls) {
  const steps = report.checkpoints ?? [];
  if (!steps.length) return;
  const row = document.createElement("div");
  row.className = "row checkpoint-nav";
  const prev = document.createElement("button"),
    next = document.createElement("button");
  prev.textContent = "Previous checkpoint";
  next.textContent = "Next checkpoint";
  const picker = document.createElement("select");
  picker.setAttribute("aria-label", "Recorded checkpoint");
  picker.add(new Option("All checkpoints", "-1"));
  steps.forEach((step, i) =>
    picker.add(
      new Option(
        i + 1 + " · Step " + step.step + " · " + step.status,
        String(i),
      ),
    ),
  );
  const info = document.createElement("output");
  function show(i) {
    picker.value = String(i);
    prev.disabled = i < 0;
    next.disabled = i >= steps.length - 1;
    const step = steps[i];
    const visible = new Set(
      (step ? steps.slice(0, i + 1) : steps).flatMap((s) => s.edges),
    );
    for (const path of map.querySelectorAll("path[data-edge]")) {
      path.classList.toggle(
        "pending-edge",
        !!step && !visible.has(path.dataset.edge),
      );
      path.classList.toggle(
        "current-edge",
        !!step && step.edges.includes(path.dataset.edge),
      );
    }
    for (const card of map.querySelectorAll(".flow-node"))
      card.classList.toggle(
        "checkpoint-next",
        step?.next === card.dataset.name,
      );
    info.textContent = step
      ? "Next · " +
        (step.next ?? "End") +
        " ‧ Writes · " +
        (step.writes.join(", ") || "None") +
        " ‧ Edges · " +
        (step.edges.join(", ") || "None")
      : steps.length +
        " saved boundaries" +
        (report.checkpointsTruncated ? " · Partial history" : "") +
        " · Inspect metadata without rerunning work.";
  }
  picker.onchange = () => show(+picker.value);
  prev.onclick = () => show(+picker.value - 1);
  next.onclick = () => show(+picker.value + 1);
  row.append(prev, picker, next);
  controls.before(row, info);
  show(-1);
}

function compareRuns(dialog, first, second) {
  const summary = document.createElement("p");
  summary.textContent =
    "Run " +
    first.id +
    " · " +
    first.status +
    " → Run " +
    second.id +
    " · " +
    second.status;
  dialog.append(summary);
  const a = first.checkpoints ?? [],
    b = second.checkpoints ?? [];
  const common = Math.min(a.length, b.length);
  let index = 0;
  const describe = (step) => [
    step.step,
    step.status,
    step.next,
    ...step.edges,
    "|",
    ...step.writes,
  ];
  while (
    index < common &&
    JSON.stringify(describe(a[index])) === JSON.stringify(describe(b[index]))
  )
    index++;
  const partial = first.checkpointsTruncated || second.checkpointsTruncated;
  const heading = document.createElement("h3");
  dialog.append(heading);
  if (!common) heading.textContent = "Checkpoint comparison unavailable";
  else if (index < common || (!partial && a.length !== b.length)) {
    heading.textContent = "First difference at checkpoint " + (index + 1);
    for (const run of [first, second]) {
      const step = run.checkpoints[index];
      const detail = document.createElement("p");
      detail.textContent =
        "Run " +
        run.id +
        " · " +
        (step
          ? [
              step.status,
              "Next · " + (step.next ?? "End"),
              "Edges · " + (step.edges.join(", ") || "None"),
              "Writes · " + (step.writes.join(", ") || "None"),
            ].join(" · ")
          : "No further checkpoint");
      dialog.append(detail);
    }
  } else
    heading.textContent = partial
      ? "Shared recorded prefix matches · Partial history"
      : "Recorded checkpoint metadata matches";
  for (const [label, left, right] of [
    ["Newly covered", first.covered, second.covered],
    ["Lost coverage", second.covered, first.covered],
    ["New blocked stages", first.blocked, second.blocked],
    ["Cleared stages", second.blocked, first.blocked],
  ]) {
    const row = document.createElement("p");
    const before = new Set(left);
    row.textContent =
      label +
      " · " +
      ([...new Set(right.filter((x) => !before.has(x)))].join(", ") || "None");
    dialog.append(row);
  }
}

function coverage(dialog, pinned, report) {
  const committed = new Set(report.covered);
  const attempted = new Set(
    report.attempted.filter((edge) => !committed.has(edge)),
  );
  const missing = report.missing.filter((edge) => !attempted.has(edge));
  const summary = document.createElement("p");
  summary.textContent =
    committed.size +
    " of " +
    (committed.size + report.missing.length) +
    " distinct edges committed. Dashed paths were attempted or untested. Counts group labels with the same endpoints.";
  const map = document.createElement("div");
  map.id = "coverage-map";
  const detail = document.createElement("p");
  detail.setAttribute("role", "status");
  const controls = document.createElement("div");
  controls.className = "row coverage-zoom";
  dialog.append(summary, controls, map, detail);
  const canvas = createCanvas(map, {
    select(name) {
      const edges = [...map.querySelectorAll("path[data-edge]")].filter((p) =>
        p.dataset.edge.split(":").includes(name),
      );
      detail.textContent =
        name +
        " · " +
        edges
          .map((p) => p.dataset.edge + " (" + p.dataset.coverage + ")")
          .join(", ");
    },
  });
  for (const [label, change] of [
    ["Zoom out", () => canvas.zoom(1 / 1.2)],
    ["Fit", () => canvas.fit()],
    ["Zoom in", () => canvas.zoom(1.2)],
  ]) {
    const control = document.createElement("button");
    control.textContent = label;
    control.onclick = change;
    controls.append(control);
  }
  canvas.render(pinned, null, true);
  for (const path of map.querySelectorAll("path[data-edge]")) {
    const edge = path.dataset.edge;
    path.dataset.coverage = committed.has(edge)
      ? "committed"
      : attempted.has(edge)
        ? "attempted"
        : "missing";
  }
  for (const [name, edges] of [
    ["Committed", report.covered],
    ["Attempted without commit", [...attempted]],
    ["Untested", missing],
  ]) {
    const line = document.createElement("p");
    line.dataset.coverage =
      name === "Committed"
        ? "committed"
        : name === "Untested"
          ? "missing"
          : "attempted";
    line.textContent = name + " · " + (edges.join(", ") || "None");
    dialog.append(line);
  }
  checkpoints(map, report, controls);
  canvas.fit();
}

export async function mountGraph(host, api, advanced = false) {
  const root = host.attachShadow({ mode: "open" });
  const sheet = (href) =>
    new Promise((resolve, reject) => {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.onload = resolve;
      link.onerror = reject;
      link.href = href;
      root.append(link);
    });
  root.innerHTML = template;
  try {
    await Promise.all(
      [
        "/designer/style.css",
        "/designer/canvas.css",
        "/graph-designer.css",
        "/graph-advanced.css",
      ].map(sheet),
    );
  } catch {
    root.textContent =
      "Could not load the graph styles. Refresh Studio to try again.";
    return;
  }
  if (!host.isConnected) return;
  const delivery = host.parentElement.querySelector("#graph-delivery");
  if (delivery) {
    const deploy = document.createElement("button");
    deploy.textContent = "Deploy";
    deploy.onclick = () => {
      const saved = delivery.querySelector("select:enabled");
      const version = root.getElementById("graph-picker").value;
      if (
        version &&
        saved &&
        [...saved.options].some((o) => o.value === version)
      ) {
        saved.value = version;
        saved.dispatchEvent(new Event("change"));
      }
      (saved ?? delivery.querySelector("button")).focus();
      delivery.scrollIntoView({ block: "center" });
    };
    root.getElementById("simulate").after(deploy);
  }
  let uncertain = "";
  async function transport(op, data, raw, history) {
    if (!host.isConnected) throw Error("Reopen the graph designer.");
    const writing = op === "save" || op === "simulate";
    if (uncertain && writing)
      throw Error("Check " + uncertain + " before trying again.");
    let reply;
    try {
      reply = await api("graph-designer", raw ?? { op, ...data });
    } catch (error) {
      if (error.message === "400" || error.message === "422")
        throw Error(
          "Check the request size, nesting, numeric precision and duplicate JSON keys.",
        );
      if (writing) {
        uncertain = op === "save" ? "Versions" : "Runs";
        throw Error(
          "Outcome unconfirmed. Check " + uncertain + " before trying again.",
        );
      }
      if (["advance", "branch", "start"].includes(op))
        throw Error(
          "Outcome unconfirmed. Refresh threads to check the saved checkpoint.",
        );
      throw Error("Could not read the project graph. Try again.");
    }
    if (!host.isConnected) throw Error("Designer closed.");
    const { used, limit, paused } = reply.limits;
    root.getElementById("graph-meter").textContent =
      used + " / " + limit + " units" + (paused ? " · Paused" : "");
    if (reply.error) throw Error(reply.error);
    if (writing)
      host.dispatchEvent(
        new CustomEvent("graph-saved", {
          bubbles: true,
          detail: reply.version,
        }),
      );
    if (op === "list" && history === uncertain) uncertain = "";
    return reply;
  }
  await mountDesigner(root, transport, {
    advanced: advanced ? (context) => {
      for (const [path, mount] of [["/graph-components.js", "mountComponents"], ["/graph-project.js", "mountProject"]]) {
        import(path).then(module => {
          if (host.isConnected) return module[mount]({ ...context, api });
        }).catch(() => {
          if (host.isConnected) root.getElementById("status").textContent = "Could not load graph tools. Refresh Studio to retry.";
        });
      }
    } : undefined,
    threads,
    composer: mountComposer,
    fixtures,
    compareRuns,
    starter,
    coverage,
  });
}
