// Offline authoring only. Drafts and results belong to this mounted view.
const example = `{
  "version": 1,
  "name": "ticket",
  "state": {},
  "inputs": [],
  "entry": "classify",
  "nodes": {
    "classify": {"next": "review"},
    "review": {"next": "__end__"}
  }
}`;

function describe(report) {
  const path = report.attempted_tools.join(" → ") || "No steps attempted";
  const units = report.spent === 1 ? "unit" : "units";
  return `${report.reason.replaceAll("_", " ")} · ${report.spent} ${units} · ${path}`;
}

export function mountSandbox(element, request) {
  // Only constant markup enters this template. Results use text nodes.
  element.innerHTML = `
    <div class="sandbox split">
      <section class="panel">
        <div class="head">
          <div>
            <h2>Workflow graph</h2>
            <p>Check a version 1 definition. Only the current view keeps your draft.</p>
          </div>
        </div>
        <div class="ops-row">
          <label>Graph JSON
            <textarea rows="11" maxlength="65536" spellcheck="false" autocomplete="off"></textarea>
          </label>
          <small>Up to 65,536 characters. Use synthetic data only.</small>
        </div>
        <div class="ops-row">
          <label>Cost limit in units
            <input type="number" required min="0" max="64" step="1" value="2">
          </label>
          <small>Harness simulates a single path of up to 64 nodes at one unit each. It skips state changes and handlers.</small>
        </div>
        <div class="foot">
          <div class="actions">
            <button type="button" class="primary" data-check="graph">Validate graph</button>
            <button type="button" data-check="simulate">Simulate path</button>
          </div>
          <p role="status">Example ready to check.</p>
        </div>
      </section>
      <section class="panel">
        <div class="head">
          <div>
            <h2>Harness scenarios</h2>
            <p>Test five built-in ticket scenarios independently of your graph. Each tool costs one unit.</p>
          </div>
          <button type="button" data-check="harness">Run scenarios</button>
        </div>
        <p class="ops-row" role="status">Run the scenarios to compare actual and expected outcomes.</p>
        <div data-results></div>
      </section>
    </div>`;

  const editor = element.querySelector("textarea");
  const budget = element.querySelector("input");
  const [validate, simulate, run] = element.querySelectorAll("[data-check]");
  const [status, suite] = element.querySelectorAll('[role="status"]');
  const results = element.querySelector("[data-results]");
  editor.value = example;

  function changed() {
    editor.removeAttribute("aria-invalid");
    status.textContent = editor.value.trim()
      ? "Draft changed. Check it again."
      : "Enter a graph definition.";
  }
  editor.oninput = budget.oninput = changed;

  async function check(op) {
    if (!editor.value.trim()) {
      changed();
      editor.focus();
      return;
    }
    const text = editor.value;
    const body = { op, text };
    if (op === "simulate") {
      if (!budget.reportValidity()) return;
      body.budget = budget.valueAsNumber;
    }
    validate.disabled = simulate.disabled = true;
    status.textContent = op === "graph" ? "Validating…" : "Simulating…";
    try {
      const result = await request(body);
      if (editor.value !== text || (op === "simulate" && body.budget !== budget.valueAsNumber)) return;
      editor.setAttribute("aria-invalid", String(!result.valid));
      if (!result.valid) {
        status.textContent = "Invalid graph — " + result.error;
      } else if (result.error) {
        status.textContent = "Simulation unavailable. " + result.error;
      } else if (result.report) {
        status.textContent = "Simulation " + describe(result.report);
      } else {
        const nodes = result.nodes === 1 ? "node" : "nodes";
        status.textContent = `Valid graph · ${result.name} · ${result.nodes} ${nodes} · starts at ${result.entry}`;
      }
    } catch {
      status.textContent = "Check unavailable. Your draft is intact. Try again.";
    } finally {
      validate.disabled = simulate.disabled = false;
    }
  }
  validate.onclick = () => check("graph");
  simulate.onclick = () => check("simulate");

  run.onclick = async () => {
    run.disabled = true;
    suite.textContent = "Running scenarios…";
    results.replaceChildren();
    try {
      const { cases } = await request({ op: "harness" });
      const entries = Object.entries(cases);
      const rows = entries.map(([name, { matched, expected_reason, report }]) => {
        const row = document.createElement("div");
        row.className = "ops-row";
        const title = document.createElement("strong");
        title.textContent = name.replaceAll("_", " ") + (matched ? " · Matched" : " · Mismatch");
        const detail = document.createElement("p");
        detail.textContent = describe(report);
        row.append(title, detail);
        if (!matched) row.append("Expected " + expected_reason.replaceAll("_", " "));
        return row;
      });
      results.replaceChildren(...rows);
      const count = entries.filter(([, item]) => item.matched).length;
      suite.textContent = `${count} of ${rows.length} scenarios matched.`;
    } catch {
      suite.textContent = "Scenarios unavailable. Try again.";
    } finally {
      run.disabled = false;
    }
  };
}
