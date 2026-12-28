// Only this mounted view owns the draft. The sandbox never receives handlers.
export function mountBuilder(el, request, prepare) {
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

  function changed() {
    revision++;
    review.disabled = save.disabled = true;
    exported = undefined;
    status.textContent = "Draft changed. Validate again before export.";
    for (const input of el.querySelectorAll("[aria-invalid]")) input.removeAttribute("aria-invalid");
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
        return invalid(input, "Enter a valid name starting with a letter or digit.");
      if (input === name) continue;
      if (seen.has(input.value)) return invalid(input, "Give each step a unique name.");
      seen.add(input.value);
    }
    const nodes = Object.fromEntries(steps.map((step, i) => [step, { next: steps[i + 1] ?? "__end__" }]));
    return JSON.stringify({ version: 1, name: name.value, state: {}, inputs: [], entry: steps[0], nodes }, null, 2);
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
    validate.disabled = simulate.disabled = review.disabled = save.disabled = true;
    status.textContent = op === "graph" ? "Validating…" : "Simulating…";
    try {
      const result = await request(body);
      if (pending !== revision) return;
      if (!result.valid || result.error) {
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
      exported = text;
      review.disabled = save.disabled = false;
    } catch {
      if (pending === revision) status.textContent = "Check unavailable. Your draft is intact. Try again.";
    } finally {
      validate.disabled = simulate.disabled = false;
    }
  }
  validate.onclick = () => check("graph");
  simulate.onclick = () => check("simulate");
  save.onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([exported], { type: "application/json" }));
    link.download = "workflow.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
}
