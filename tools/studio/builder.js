// The sandbox receives the ordered path only. Project configuration has separate review.
export function mountBuilder(
  el,
  request,
  prepare,
  focused = false,
  saved = [],
) {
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
  // Row identities never leave this editor. Undo restores the original bindings.
  let keys = steps.map(() => ({}));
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
        [keys[target], keys[index]] = [keys[index], keys[target]];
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
        const [key] = keys.splice(index, 1);
        const [removed] = steps.splice(index, 1);
        render(Math.min(index, steps.length - 1));
        undo.hidden = false;
        undo.onclick = () => {
          keys.splice(index, 0, key);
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
    keys.push({});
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

    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  if (focused) editor = enhance();
  return editor;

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
      "Saved revisions last for this session. Download a copy before reloading, switching projects or signing out.";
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
    const checks = document.createElement("div");
    checks.className = "workflow-checks";
    checks.innerHTML = `
      <button type="button">Test budget limits</button>
      <small>Run at the exact cost and one unit below it.</small>
      <div role="status"></div>`;
    status.after(checks);
    const runChecks = checks.querySelector("button");
    const results = checks.querySelector("div");
    runChecks.onclick = async () => {
      const text = definition();
      if (!text) return;
      const ticket = revision;
      runChecks.disabled = true;
      results.textContent = "Testing two budgets…";
      try {
        for (const limit of [steps.length, steps.length - 1]) {
          const { report } = await request({
            op: "simulate",
            text,
            budget: limit,
          });
          if (ticket !== revision || !view.isConnected) return;
          if (!report) throw Error();
          if (limit === steps.length) results.replaceChildren();
          const full = limit === steps.length;
          const matched =
            report.spent === limit &&
            report.reason === (full ? "passed" : "cost_limit") &&
            report.passed === full &&
            JSON.stringify(report.attempted_tools) ===
              JSON.stringify(steps.slice(0, limit));
          const line = document.createElement("p");
          line.className = matched ? "signal-good" : "signal-amber";
          line.textContent =
            (matched ? "Expected" : "Unexpected") +
            " · " +
            report.spent +
            "/" +
            limit +
            " units · " +
            (report.reason === "cost_limit"
              ? "Stopped before " + steps[report.attempted_tools.length]
              : report.reason.replaceAll("_", " "));
          results.append(line);
        }
      } catch {
        if (ticket === revision)
          results.textContent =
            "Checks incomplete. Validate the steps and try again.";
      } finally {
        runChecks.disabled = false;
      }
    };
    const history = [];
    let cursor = -1;
    let restoring = false;
    const snapshot = () => ({
      name: name.value,
      steps: [...steps],
      budget: budget.value,
    });

    let notify;
    function canReset() {
      const project = el.parentElement.querySelector(".workflow-project");
      if (project?.hasAttribute("data-writing")) {
        status.textContent = "Wait for the project change to finish.";
        return false;
      }
      return (
        !project?.hasAttribute("data-dirty") ||
        confirm(
          "Discard unsaved project configuration? Session drafts contain steps and budget only.",
        )
      );
    }
    function reset(draft) {
      replace(draft);
      notify?.("reset");
    }
    const files = draftFiles(view, snapshot, reset, saved, canReset);
    function incoming(draft) {
      if (!canReset()) return false;
      reset(draft);
      return true;
    }
    function sync() {
      results.replaceChildren();
      if (!restoring) {
        history.splice(cursor + 1);
        history.push({ ...snapshot(), keys: [...keys] });
        if (history.length > 65) history.shift();
        cursor = history.length - 1;
      }
      files.sync();
      notify?.();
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
    function replace(draft, replay = false, append = false) {
      keys = replay
        ? [...draft.keys]
        : draft.steps.map((_, i) => (append && keys[i]) || {});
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
      if (!canReset()) return;
      reset({ name: title, steps: path, budget: path.length });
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
    open.onclick = () => loadDraft(view, request, snapshot, incoming);
    sync();
    function pending() {
      state.textContent = "Checking draft…";
      for (const mark of list.querySelectorAll(".step-result")) mark.remove();
    }
    return {
      snapshot,
      keys: () => keys,
      append: (draft) => replace(draft, false, true),
      replace,
      dirty: () => view.hasAttribute("data-dirty"),
      subscribe: (fn) => {
        notify = fn;
      },
      markSaved: files.markSaved,
      sync,
      pending,
      failed: () => {
        state.textContent = "Check failed";
      },
      report,
      compare: (item) => loadDraft(view, request, snapshot, incoming, item),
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

function loadDraft(view, request, snapshot, incoming, item) {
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
        if (!incoming(draft)) return;
        dialog.close();
        view.querySelector('input:not([type="file"])').focus();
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

// Drafts are editable data. They never carry validated or approved status.
function draftFile(file) {
  const field = (value) =>
    typeof value === "string" && value.length <= 63 && !/[\r\n]/.test(value);
  if (
    !file ||
    file.format !== "maple.workflow-draft" ||
    Object.keys(file).sort().join(",") !== "budget,format,name,steps" ||
    !field(file.name) ||
    !Array.isArray(file.steps) ||
    file.steps.length > 64 ||
    !file.steps.every(field) ||
    typeof file.budget !== "string" ||
    file.budget.length > 63
  )
    throw Error();
  const number = document.createElement("input");
  number.type = "number";
  number.value = file.budget;
  if (number.value !== file.budget) throw Error();
  return { name: file.name, steps: file.steps, budget: file.budget };
}

function draftFiles(view, snapshot, replace, saved, canReset) {
  const library = document.createElement("div");
  library.className = "workflow-tools workflow-library workflow-files";
  library.innerHTML = `
    <div class="actions">
      <button type="button" class="primary" aria-keyshortcuts="Control+S Meta+S">Save draft</button>
      <select aria-label="Saved revisions"></select>
      <button type="button">Restore</button>
    </div>
    <div class="actions">
      <button type="button">Download copy</button>
      <button type="button">Open draft</button>
      <input type="file" accept=".json,application/json" aria-label="Draft file" hidden>
    </div>
    <small role="status"></small>`;
  view.prepend(library);
  const [keep, restore, save, open] = library.querySelectorAll("button");
  const revisions = library.querySelector("select");
  const input = library.querySelector("input");
  const message = library.querySelector("small");
  let baseline = JSON.stringify(snapshot());
  let loaded = "";
  let token = 0;
  function list() {
    revisions.replaceChildren();
    for (const [index, draft] of saved.entries()) {
      revisions.prepend(
        new Option(
          `#${index + 1} · ${draft.name || "Untitled"} · ${draft.steps.length} steps`,
          String(index),
        ),
      );
    }
    if (!saved.length) revisions.add(new Option("No saved revisions"));
    revisions.selectedIndex = 0;
    revisions.disabled = restore.disabled = !saved.length;
  }
  list();
  keep.onclick = () => {
    token++;
    if (saved.length >= 128) {
      message.textContent =
        "128 revisions saved. Download a copy to keep further edits.";
      return;
    }
    const draft = snapshot();
    saved.push(draft);
    baseline = JSON.stringify(draft);
    loaded = "Saved revision #" + saved.length;
    list();
    sync();
  };
  restore.onclick = () => {
    if (!canReset()) return;
    const index = Number(revisions.value);
    if (
      view.hasAttribute("data-dirty") &&
      !confirm(
        "Replace unsaved changes with this revision? You can undo this change.",
      )
    )
      return;
    token++;
    const draft = saved[index];
    baseline = JSON.stringify(draft);
    loaded = "Restored revision #" + (index + 1);
    replace(draft);
    view.querySelector('input:not([type="file"])').focus();
  };

  function sync() {
    const dirty = JSON.stringify(snapshot()) !== baseline;
    view.toggleAttribute("data-dirty", dirty);
    message.textContent = dirty ? "Unsaved changes" : loaded || "Starter draft";
  }
  save.onclick = () => {
    token++;
    const draft = snapshot();
    const link = document.createElement("a");
    try {
      const body = JSON.stringify(
        { format: "maple.workflow-draft", ...draft },
        null,
        2,
      );
      draftFile(JSON.parse(body));
      link.download =
        (draft.name.replace(/[^a-zA-Z0-9_-]/g, "_") || "workflow") +
        ".draft.json";
      link.href = URL.createObjectURL(
        new Blob([body], { type: "application/json" }),
      );
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      link.click();
      message.textContent = "Check Downloads for " + link.download;
    } catch {
      message.textContent =
        "Could not save. Check field lengths and try again.";
    }
  };
  view.addEventListener("keydown", (e) => {
    if (
      (e.metaKey || e.ctrlKey) &&
      e.key.toLowerCase() === "s" &&
      !view.querySelector("dialog[open]")
    ) {
      e.preventDefault();
      if (!e.repeat) keep.click();
    }
  });
  open.onclick = () => input.click();
  input.onchange = async () => {
    const file = input.files[0];
    input.value = "";
    if (!file) return;
    const id = ++token;
    const before = JSON.stringify(snapshot());
    message.textContent = "Opening draft…";
    try {
      if (!file.size || file.size > 65536) throw Error();
      const raw = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      const draft = draftFile(JSON.parse(raw));
      if (!view.isConnected || id !== token) return;
      if (
        before !== JSON.stringify(snapshot()) ||
        view.querySelector("dialog[open]")
      ) {
        message.textContent = "Editor changed. Open the file again.";
        return;
      }
      if (
        view.hasAttribute("data-dirty") &&
        !confirm(
          "Replace unsaved edits with this file? You can undo this change.",
        )
      )
        return sync();
      if (!canReset()) return sync();
      baseline = JSON.stringify(draft);
      loaded = "Opened from file";
      replace(draft);
      view.querySelector('input:not([type="file"])').focus();
    } catch {
      if (id === token)
        message.textContent =
          "Choose a MAPLE draft up to 64 KiB. For definitions, use Import JSON.";
    }
  };
  sync();
  return {
    sync,
    markSaved() {
      token++;
      baseline = JSON.stringify(snapshot());
      loaded = "Saved in project";
      sync();
    },
  };
}
