import { createCanvas } from "/designer/canvas.js";
import { stateChip } from "./states.js";

const style = document.createElement("link");
style.rel = "stylesheet";
style.href = "/graph-runtime.css";
document.head.append(style);

const states = new Map([
  ["ready", "Queued"],
  ["leased", "Running"],
  ["awaiting_approval", "Awaiting independent approval"],
  ["needs_reconciliation", "Needs reconciliation"],
  ["resolved", "Closed after reconciliation"],
  ["failed", "Failed"],
  ["completed", "Completed"],
]);

function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function fields(form, inputs) {
  const entries = Object.entries(inputs).map(([name, type]) => {
    const label = element("label", name + " · " + type);
    const field = document.createElement(
      type === "boolean" ? "select" : "input",
    );
    field.required = true;
    if (type === "boolean") {
      field.add(new Option("Choose a value", ""));
      for (const value of ["true", "false"])
        field.add(new Option(value, value));
    } else if (type === "string") field.maxLength = 4096;
    else {
      field.type = "number";
      field.step = type === "integer" ? "1" : "any";
      if (type === "integer") {
        field.oninput = () =>
          field.setCustomValidity(
            Number.isSafeInteger(field.valueAsNumber)
              ? ""
              : "Enter a whole number within the safe integer range.",
          );
      }
    }
    label.append(field);
    form.append(label);
    return [
      name,
      () =>
        type === "boolean"
          ? field.value === "true"
          : type === "string"
            ? field.value
            : field.valueAsNumber,
    ];
  });
  return () =>
    Object.fromEntries(entries.map(([name, read]) => [name, read()]));
}

export async function mountRuntime(host, request, initial = {}) {
  const find = (selector) => host.querySelector(selector);
  host.innerHTML =
    '<div class="pad" role="status">Loading registered graphs…</div>';
  let catalog;
  try {
    catalog = await request({ op: "catalog" });
    if (!Array.isArray(catalog.deployments)) throw Error("Catalog unavailable");
  } catch {
    if (!host.isConnected) return;
    const retry = element("button", "Retry");
    retry.onclick = () => mountRuntime(host, request, initial);
    find("div").replaceChildren("Could not load registered graphs. ", retry);
    return;
  }
  if (!host.isConnected) return;
  if (!catalog.deployments.length) {
    find("div").textContent = "No registered graphs in this workspace.";
    return;
  }
  // Static template only. Deployment and receipt data use DOM text nodes.
  host.innerHTML = `
    <div class="rt-head pad">
      <div><h2>Registered execution</h2><p></p></div>
      <label>Deployment<select></select></label>
    </div>
    <div class="rt-body">
      <div class="rt-map">
        <div class="rt-board"></div>
        <div class="rt-tools">
          <output></output>
          <div><button aria-label="Zoom out">−</button><button>Fit</button><button aria-label="Zoom in">+</button></div>
        </div>
      </div>
      <div class="rt-inspector pad">
        <form class="rt-submit" autocomplete="off" hidden>
          <h3>New run</h3>
          <div></div>
          <button class="primary">Review run</button>
        </form>
        <section class="rt-progress" hidden>
          <h3 tabindex="-1">Run ID</h3><code id="runtime-id"></code>
          <div role="status"></div>
          <p role="alert"></p>
          <div class="rt-actions"><button>Refresh status</button><button>Back</button></div>
          <details hidden><summary>Recent events</summary><ol></ol></details>
        </section>
        <form class="rt-open" autocomplete="off">
          <h3>Find a run</h3>
          <label>Run ID<input required maxlength="128" pattern="[A-Za-z0-9][A-Za-z0-9_.:\\-]{0,127}" spellcheck="false"></label>
          <button>Open run</button>
        </form>
      </div>
    </div>
    <dialog aria-labelledby="rt-title">
      <h2 id="rt-title">Confirm execution</h2><p></p><pre tabindex="0"></pre><code></code>
      <p>Keep this ID to reopen the run. Workers can continue after you disconnect.</p>
      <div class="actions"><button autofocus>Cancel</button><button class="primary">Confirm run</button></div>
    </dialog>`;
  const picker = find("select"),
    submit = find(".rt-submit"),
    open = find(".rt-open");
  if (initial.production) {
    find("h2").textContent = "Production workflows";
    find("#rt-title").textContent = "Confirm production run";
  }
  const progress = find(".rt-progress"),
    status = find('[role="status"]'),
    alert = find('[role="alert"]');
  const dialog = find("dialog"),
    [refresh, back] = progress.querySelectorAll("button");
  const [out, fit, zoom] = host.querySelectorAll(".rt-tools button");
  const canvas = createCanvas(find(".rt-board"), { select });
  out.onclick = () => canvas.zoom(0.8);
  fit.onclick = canvas.fit;
  zoom.onclick = () => canvas.zoom(1.25);
  const author = catalog.canSubmit === true;
  const selected = () => catalog.deployments[picker.selectedIndex];
  let read, timer, current, latest, submitted;

  function select(name) {
    const plan = selected();
    // Auto-layout keeps designer coordinates from hiding branches in a narrow inspector.
    canvas.render(
      { graph: plan.graph, positions: {}, policy: { rules: [] } },
      name,
      true,
    );
    const active = find('.flow-node[aria-pressed="true"]');
    find("output").textContent = [
      name,
      plan.effects.includes(name) ? "External effect" : "Pure",
      active?.getAttribute("aria-description"),
    ]
      .filter(Boolean)
      .join(" · ");
    markNodes();
  }
  function markNodes() {
    for (const card of host.querySelectorAll(".flow-node")) {
      const name = card.dataset.name;
      const note = card.querySelector(".flow-copy span");
      note.dataset.kind ??= note.textContent;
      const next = latest?.next === name;
      const done = latest?.completed.includes(name);
      card.classList.toggle("rt-done", !!done);
      card.classList.toggle("rt-next", next);
      note.textContent = [
        note.dataset.kind,
        next ? "Next" : done ? "Completed" : "",
      ]
        .filter(Boolean)
        .join(" · ");
    }
  }
  for (const plan of catalog.deployments)
    picker.add(new Option(plan.capability));
  picker.onchange = () => {
    const plan = selected();
    const description = find(".rt-head p");
    description.title = plan.implementation;
    description.textContent =
      plan.graph.name +
      " · " +
      plan.implementation.replace(/([a-f0-9]{12})[a-f0-9]{52}$/, "$1…") +
      (author ? " · Independent workers" : " · Read only");
    submit.hidden = !author;
    find(".rt-submit div").replaceChildren();
    if (author) read = fields(find(".rt-submit div"), plan.inputs);
    open.reset();
    select(plan.graph.entry);
    canvas.fit();
  };
  if (initial.capability) {
    picker.value = initial.capability;
    if (!selected()) {
      host.replaceChildren(
        element("p", "Deployment unavailable. Refresh the list and try again."),
      );
      return;
    }
  }
  picker.onchange();

  submit.onsubmit = (event) => {
    event.preventDefault();
    const plan = selected(),
      runId = "run-" + crypto.randomUUID();
    const inputs = read();
    find("dialog p").textContent =
      plan.capability +
      " · " +
      plan.implementation +
      " · " +
      (plan.effects.length
        ? "External effects at " + plan.effects.join(", ")
        : "No external effects");
    find("dialog code").textContent = runId;
    find("dialog pre").textContent = JSON.stringify(inputs, null, 2);
    find("dialog button").onclick = () => dialog.close();
    find("dialog .primary").onclick = () => {
      dialog.close();
      start(runId, inputs);
    };
    dialog.onclose = () => {
      if (dialog.open) return;
      find("dialog .primary").onclick = null;
      find("dialog pre").textContent = "";
    };
    dialog.showModal();
  };
  open.onsubmit = (event) => {
    event.preventDefault();
    start(find(".rt-open input").value);
  };
  if (initial.runId && initial.capability) start(initial.runId);
  function start(runId, inputs) {
    if (current) return;
    submitted = !!inputs;
    current = { runId, capability: selected().capability };
    submit.hidden = open.hidden = picker.disabled = true;
    progress.hidden = false;
    find("#runtime-id").textContent = runId;
    find(".rt-progress h3").focus();
    status.textContent = inputs ? "Submitting run…" : "Checking status…";
    update(inputs);
  }
  back.onclick = () => {
    if (
      submitted &&
      !latest &&
      !confirm(
        "Submission unconfirmed. Keep this ID and check it before starting another run. Leave this receipt?",
      )
    )
      return;
    clearTimeout(timer);
    latest = current = null;
    progress.hidden = true;
    submit.hidden = !author;
    open.hidden = picker.disabled = false;
    find("details").hidden = true;
    find("details").open = false;
    markNodes();
    (author ? find(".rt-submit button") : find(".rt-open input")).focus();
  };
  refresh.onclick = () => update();
  async function update(inputs) {
    clearTimeout(timer);
    refresh.disabled = back.disabled = true;
    if (inputs) host.setAttribute("aria-busy", "true");
    alert.textContent = "";
    try {
      const result = await request(
        inputs
          ? { ...current, op: "submit", inputs }
          : { ...current, op: "status" },
      );
      if (!host.isConnected) return;
      if (typeof result.error === "string") {
        status.textContent = latest
          ? "Status out of date"
          : submitted
            ? "Submission unconfirmed"
            : "Status unavailable";
        alert.textContent = result.error;
        return;
      }
      if (
        result.runId !== current.runId ||
        result.capability !== current.capability ||
        !Number.isSafeInteger(result.generation) ||
        (latest && result.generation < latest.generation) ||
        !states.has(result.state) ||
        !Array.isArray(result.events) ||
        !Array.isArray(result.completed)
      )
        throw Error("Receipt unavailable");
      if (submitted && !latest) submit.reset();
      const { state, generation, active, next } = result;
      const polling =
        active && !["resolved", "failed", "completed"].includes(state);
      const summary =
        "Generation " +
        generation +
        (next ? " · Next " + next : "") +
        (!active
          ? " · Deployment inactive"
          : polling
            ? " · Auto-refresh on"
            : "");
      if (status.textContent !== states.get(state) + summary)
        status.replaceChildren(
          stateChip(state, states.get(state)),
          element("p", summary),
        );
      if (initial.onStatus && result.state !== latest?.state)
        initial.onStatus();
      latest = result;
      markNodes();
      find("details").hidden = !result.events.length;
      find("ol").replaceChildren(
        ...result.events
          .slice()
          .reverse()
          .map((event) =>
            element(
              "li",
              event.event.replaceAll("_", " ") +
                " · Generation " +
                event.generation +
                " · " +
                new Date(event.recorded).toLocaleString(),
            ),
          ),
      );
      if (polling)
        timer = setTimeout(() => {
          if (host.isConnected) update();
        }, 2000);
    } catch {
      status.textContent = latest
        ? "Status out of date"
        : submitted
          ? "Submission unconfirmed"
          : "Status unavailable";
      alert.textContent =
        "Status unavailable. Check the deployment and run ID. Refresh status before starting another run.";
    } finally {
      host.removeAttribute("aria-busy");
      refresh.disabled = back.disabled = false;
    }
  }

  // Lab approvals append immutable deployments. Keep the open receipt and draft inputs.
  initial.onCatalogReady?.(({ deployments }) => {
    for (const plan of deployments) {
      if (catalog.deployments.some((old) => old.capability === plan.capability))
        continue;
      catalog.deployments.push(plan);
      picker.add(new Option(plan.capability));
    }
  });
}
