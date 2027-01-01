// Only this mounted view owns the draft. The sandbox never receives handlers.
export function mountBuilder(el, request, prepare, focused = false) {
  el.innerHTML = `
    <div class="builder split">
      <section class="panel">
        <div class="head"><div>
          <h2>Workflow path</h2>
          <p>Steps run in order. Export before leaving this view to keep your work.</p>
        </div></div>
        <div class="pad">
          <label>Workflow name<input maxlength="63" autocomplete="off" value="ticket"></label>
          <small id="builder-help">Start names with a letter or digit. Use up to 63 English letters, digits, dots, hyphens or underscores.</small>
          <ol aria-label="Steps"></ol>
          <div class="actions">
            <button type="button">Add step</button>
            <button type="button" hidden>Undo removal</button>
            <small></small>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="head"><div>
          <h2>Sandbox</h2>
          <p>Each step costs one unit. Simulation skips handlers and state changes.</p>
        </div></div>
        <div class="pad">
          <label>Cost limit in units<input type="number" required min="0" max="64" value="2"></label>
          <div class="actions">
            <button type="button" class="primary">Validate workflow</button>
            <button type="button">Simulate cost</button>
          </div>
          <p role="status" id="builder-status">Validate to export a version 1 definition.</p>
        </div>
        <div class="foot">
          <button type="button" disabled>Export JSON</button>
          <small>Version 1</small>
        </div>
      </section>
    </div>`;

  const [name, budget] = el.querySelectorAll("input");
  const [add, undo, validate, simulate, save] = el.querySelectorAll("button");
  const status = el.querySelector('[role="status"]');
  const list = el.querySelector("ol");
  const count = el.querySelector(".actions small");
  const steps = ["classify", "review"];
  let revision = 0;
  let exported;
  const review = document.createElement("button");
  review.type = "button";
  review.disabled = true;
  review.textContent = "Prepare for review";
  review.onclick = () => prepare(exported);
  save.after(review);
  name.setAttribute("aria-describedby", "builder-help builder-status");

  let editor;
  function changed() {
    revision++;
    editor?.sync();
    review.disabled = save.disabled = true;
    exported = undefined;
    status.textContent = "Draft changed. Validate again before export.";
    for (const input of el.querySelectorAll("[aria-invalid]"))
      input.removeAttribute("aria-invalid");
  }
  name.oninput = budget.oninput = changed;

  function render(focusIndex) {
    list.replaceChildren();
    steps.forEach((value, index) => {
      const row = document.createElement("li");
      row.innerHTML = `
        <label><span></span><input maxlength="63" autocomplete="off" aria-describedby="builder-help builder-status"></label>
        <div class="actions">
          <button type="button">↑</button>
          <button type="button">↓</button>
          <button type="button">Remove</button>
        </div>`;
      const input = row.querySelector("input");
      const [up, down, remove] = row.querySelectorAll("button");
      row.querySelector("span").textContent = String(index + 1);
      input.setAttribute("aria-label", "Step " + (index + 1));
      input.value = value;
      input.oninput = () => {
        steps[index] = input.value;
        changed();
      };
      function move(target) {
        [steps[target], steps[index]] = [steps[index], steps[target]];
        render(target);
      }
      up.disabled = index === 0;
      down.disabled = index === steps.length - 1;
      up.setAttribute("aria-label", `Move step ${index + 1} up`);
      down.setAttribute("aria-label", `Move step ${index + 1} down`);
      remove.setAttribute("aria-label", `Remove step ${index + 1}`);
      up.onclick = () => move(index - 1);
      down.onclick = () => move(index + 1);
      remove.onclick = () => {
        const [removed] = steps.splice(index, 1);
        render(Math.min(index, steps.length - 1));
        undo.hidden = false;
        undo.onclick = () => {
          steps.splice(index, 0, removed);
          render(index);
        };
      };
      list.append(row);
    });
    add.disabled = steps.length >= 64;
    undo.hidden = true;
    count.textContent = `${steps.length} of 64 steps`;
    if (focusIndex !== undefined) {
      changed();
      (list.children[focusIndex]?.querySelector("input") ?? add).focus();
    }
  }
  add.onclick = () => {
    steps.push("");
    render(steps.length - 1);
  };
  render();

  function invalid(field, message) {
    status.textContent = message;
    field.setAttribute("aria-invalid", "true");
    field.focus();
  }
  function definition() {
    if (!steps.length) return invalid(add, "Add a step to start the workflow.");
    const seen = new Set();
    for (const input of [name, ...list.querySelectorAll("input")]) {
      if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$/.test(input.value))
        return invalid(
          input,
          "Enter a valid name starting with a letter or digit.",
        );
      if (input === name) continue;
      if (seen.has(input.value))
        return invalid(input, "Give each step a unique name.");
      seen.add(input.value);
    }
    const nodes = Object.fromEntries(
      steps.map((step, i) => [step, { next: steps[i + 1] ?? "__end__" }]),
    );
    return JSON.stringify(
      {
        version: 1,
        name: name.value,
        state: {},
        inputs: [],
        entry: steps[0],
        nodes,
      },
      null,
      2,
    );
  }

  async function check(op) {
    const text = definition();
    if (!text) return;
    const body = { op, text };
    if (op === "simulate") {
      if (!budget.reportValidity()) return;
      body.budget = budget.valueAsNumber;
    }
    const pending = revision;
    editor?.pending();
    validate.disabled =
      simulate.disabled =
      review.disabled =
      save.disabled =
        true;
    status.textContent = op === "graph" ? "Validating…" : "Simulating…";
    try {
      const result = await request(body);
      if (pending !== revision) return;
      if (!result.valid || result.error) {
        editor?.failed();
        status.textContent = result.error || "Check unavailable. Try again.";
        return;
      }
      if (op === "graph") {
        status.textContent = `Valid workflow · ${result.name} · starts at ${result.entry}`;
      } else {
        const { reason, spent, attempted_tools } = result.report;
        const path = attempted_tools.join(" → ") || "No steps attempted";
        status.textContent = `Simulation · ${reason.replaceAll("_", " ")} · ${spent} ${spent === 1 ? "unit" : "units"} · ${path}`;
      }
      editor?.report(result.report);
      exported = text;
      review.disabled = save.disabled = false;
    } catch {
      if (pending === revision) editor?.failed();
      if (pending === revision)
        status.textContent =
          "Check unavailable. Your draft is intact. Try again.";
    } finally {
      validate.disabled = simulate.disabled = false;
    }
  }
  validate.onclick = () => check("graph");
  simulate.onclick = () => check("simulate");
  save.onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([exported], { type: "application/json" }),
    );
    link.download = "workflow.json";
    link.click();
    el.querySelector(".workflow-editor")?.removeAttribute("data-dirty");
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  if (focused) editor = enhance();
  return editor?.compare;

  function enhance() {
    const view = el.querySelector(".builder");
    view.classList.add("workflow-editor");
    const bar = document.createElement("div");
    bar.className = "workflow-tools";
    bar.innerHTML = `
      <div class="actions">
        <select aria-label="Starting workflow">
          <option>New workflow</option><option>Ticket triage</option>
          <option>Invoice review</option><option>Employee onboarding</option>
        </select>
        <button type="button">Start draft</button>
        <button type="button">Import JSON</button>
      </div>
      <div class="actions">
        <small>Draft</small>
        <button type="button" disabled>Undo</button>
        <button type="button" disabled>Redo</button>
      </div>`;
    view.prepend(bar);
    const [start, open, back, forward] = bar.querySelectorAll("button");
    const templates = [
      ["workflow", "start"],
      ["ticket", "classify", "review"],
      [
        "invoice_review",
        "receive",
        "verify_supplier",
        "check_amount",
        "record_decision",
      ],
      [
        "onboarding",
        "check_request",
        "prepare_access",
        "verify_setup",
        "close_request",
      ],
    ];
    const state = bar.querySelector("small");
    const heading = list.closest("section").querySelector(".head");
    heading.querySelector("h2").textContent = "Workflow steps";
    heading.querySelector("p").textContent =
      "Steps run in order. Export your draft before leaving.";
    const sandbox = budget.closest("section");
    sandbox.querySelector("h2").textContent = "Test and review";
    sandbox.querySelector(".head p").textContent =
      "Simulate the path at one unit per step. No handlers run.";
    sandbox.querySelector(".foot small").textContent = "JSON v1";
    const meter = document.createElement("div");
    meter.className = "workflow-meter";
    meter.innerHTML =
      '<span></span><progress aria-label="Estimated units within budget"></progress>';
    budget.parentNode.after(meter);
    const history = [];
    let cursor = -1;
    let restoring = false;
    const snapshot = () => ({
      name: name.value,
      steps: [...steps],
      budget: budget.value,
    });

    function sync() {
      if (!restoring) {
        history.splice(cursor + 1);
        history.push(snapshot());
        if (history.length > 65) history.shift();
        cursor = history.length - 1;
      }
      view.toggleAttribute("data-dirty", revision > 0);
      back.disabled = cursor <= 0;
      forward.disabled = cursor >= history.length - 1;
      const limit = budget.valueAsNumber;
      const valid = budget.validity.valid;
      const over = steps.length - limit;
      const progress = meter.querySelector("progress");
      progress.max = Math.max(1, steps.length, valid ? limit : 0);
      progress.value = steps.length;
      meter.classList.toggle("over", valid && over > 0);
      meter.querySelector("span").textContent = valid
        ? steps.length +
          " units estimated · " +
          (over > 0 ? over + " over limit" : -over + " remaining")
        : "Set a whole number from 0 to 64.";
      state.textContent = revision ? "Edited draft" : "Starter draft";
      for (const mark of list.querySelectorAll(".step-result")) mark.remove();
    }
    function replace(draft, replay = false) {
      name.value = draft.name;
      budget.value = draft.budget;
      steps.splice(0, steps.length, ...draft.steps);
      restoring = replay;
      render();
      changed();
      restoring = false;
      undo.hidden = true;
    }
    back.onclick = () => replace(history[--cursor], true);
    forward.onclick = () => replace(history[++cursor], true);
    start.onclick = () => {
      const [title, ...path] =
        templates[bar.querySelector("select").selectedIndex];
      replace({ name: title, steps: path, budget: path.length });
      name.focus();
      name.select();
    };
    function report(result) {
      state.textContent = !result
        ? "Validated"
        : result.passed
          ? "Simulation passed"
          : "Simulation stopped";
      for (const mark of list.querySelectorAll(".step-result")) mark.remove();
      if (!result) return;
      for (const [index, row] of [...list.children].entries()) {
        const mark = document.createElement("small");
        const visited = result.attempted_tools[index] === steps[index];
        const stopped =
          index === result.attempted_tools.length &&
          result.reason === "cost_limit";
        mark.className =
          "step-result " +
          (visited ? "signal-good" : stopped ? "signal-amber" : "");
        mark.textContent = visited
          ? "Simulated"
          : stopped
            ? "Budget stop"
            : "Not reached";
        row.querySelector("label").append(mark);
      }
    }
    open.onclick = () => loadDraft(view, request, snapshot, replace);
    sync();
    function pending() {
      state.textContent = "Checking draft…";
      for (const mark of list.querySelectorAll(".step-result")) mark.remove();
    }
    return {
      sync,
      pending,
      failed: () => {
        state.textContent = "Check failed";
      },
      report,
      compare: (item) => loadDraft(view, request, snapshot, replace, item),
    };
  }
}

// Only the exact stateless chain can round-trip through the ordered editor.
function pathFrom(text) {
  const graph = JSON.parse(text);
  const keys = (obj, expected) =>
    obj &&
    typeof obj === "object" &&
    !Array.isArray(obj) &&
    Object.keys(obj).sort().join(" ") === expected;
  if (
    !keys(graph, "entry inputs name nodes state version") ||
    graph.version !== 1 ||
    !Array.isArray(graph.inputs) ||
    graph.inputs.length ||
    !keys(graph.state, "") ||
    !graph.nodes ||
    Array.isArray(graph.nodes)
  )
    return;
  const path = [];
  let next = graph.entry;
  while (next !== "__end__") {
    if (
      path.includes(next) ||
      path.length >= 64 ||
      !Object.hasOwn(graph.nodes, next)
    )
      return;
    const node = graph.nodes[next];
    if (!keys(node, "next")) return;
    path.push(next);
    next = node.next;
  }
  if (!path.length || path.length !== Object.keys(graph.nodes).length) return;
  return { name: graph.name, steps: path, budget: path.length };
}

function loadDraft(view, request, snapshot, replace, item) {
  const dialog = document.createElement("dialog");
  dialog.className = "workflow-import";
  dialog.setAttribute("aria-labelledby", "workflow-source");
  dialog.innerHTML = `
    <h2 id="workflow-source"></h2>
    <p></p>
    <details>
      <summary>Source definition</summary>
      <label>Workflow file<input type="file" accept=".json,application/json"></label>
      <label>Workflow JSON<textarea rows="7" maxlength="65536" spellcheck="false"></textarea></label>
    </details>
    <div role="status"></div>
    <div class="workflow-diff"></div>
    <div class="actions">
      <button type="button">Cancel</button>
      <button type="button">Check definition</button>
      <button type="button" class="primary" disabled>Use as draft</button>
    </div>`;
  const [close, check, apply] = dialog.querySelectorAll("button");
  const text = dialog.querySelector("textarea");
  const file = dialog.querySelector("input");
  file.parentElement.hidden = !!item;
  dialog.querySelector("details").open = !item;
  const status = dialog.querySelector('[role="status"]');
  const diff = dialog.querySelector(".workflow-diff");
  const title = dialog.querySelector("h2");
  title.textContent = item
    ? "Compare with " + item.name + " · " + item.version
    : "Import workflow";
  dialog.querySelector("p").textContent =
    "Use an exported linear workflow. The new draft starts with one budget unit per step. You can undo this change.";
  let serial = 0;
  text.oninput = () => {
    serial++;
    check.disabled = false;
    apply.disabled = true;
    status.textContent = "";
    diff.replaceChildren();
  };
  file.onchange = async () => {
    const source = file.files[0];
    if (!source) return;
    text.value = "";
    text.oninput();
    const ticket = serial;
    if (!source.size || source.size > 65536) {
      status.textContent = "Choose a nonempty JSON file up to 64 KiB.";
      return;
    }
    check.disabled = true;
    try {
      const raw = new TextDecoder("utf-8", { fatal: true }).decode(
        await source.arrayBuffer(),
      );
      if (ticket !== serial || !dialog.open) return;
      text.value = raw;
      status.textContent = "Check the definition before using this draft.";
    } catch {
      if (ticket === serial)
        status.textContent = "Unable to read the file as UTF-8 JSON.";
    } finally {
      if (ticket === serial) check.disabled = false;
    }
  };
  check.onclick = async () => {
    const value = text.value;
    const ticket = ++serial;
    check.disabled = apply.disabled = true;
    diff.replaceChildren();
    status.textContent = "Checking definition…";
    try {
      const result = await request({ op: "graph", text: value });
      if (ticket !== serial || !dialog.open) return;
      if (!result.valid) {
        status.textContent = result.error || "Check the workflow definition.";
        return;
      }
      const draft = pathFrom(value);
      if (!draft) {
        status.textContent =
          "This editor supports up to 64 ordered steps without state. Use Graph Designer for more complex definitions.";
        return;
      }
      const current = snapshot();
      status.textContent = draft.name + " · " + draft.steps.length + " steps";
      const table = document.createElement("table");
      table.innerHTML =
        "<thead><tr><th>Step</th><th>Current draft</th><th>Incoming draft</th></tr></thead><tbody></tbody>";
      for (
        let i = 0;
        i < Math.max(current.steps.length, draft.steps.length);
        i++
      ) {
        const row = table.tBodies[0].insertRow();
        row.insertCell().textContent = String(i + 1);
        row.insertCell().textContent = current.steps[i] ?? "—";
        row.insertCell().textContent = draft.steps[i] ?? "—";
        if (current.steps[i] !== draft.steps[i])
          row.cells[2].className = "signal-amber";
      }
      diff.append(table);
      apply.disabled = false;
      apply.onclick = () => {
        replace(draft);
        dialog.close();
        view.querySelector("input").focus();
      };
    } catch {
      if (ticket === serial)
        status.textContent =
          "Check unavailable. Your draft is intact. Try again.";
    } finally {
      if (ticket === serial) check.disabled = false;
    }
  };
  close.onclick = () => dialog.close();
  dialog.onclose = () => dialog.remove();
  view.append(dialog);
  dialog.showModal();
  if (item) {
    text.value = item.text;
    text.readOnly = true;
    check.click();
  } else text.focus();
}
