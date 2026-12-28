import { stateChip, tone } from "./states.js";
// Only passive ConnectorManager snapshots. Refresh never probes a provider.
function node(tag, text = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}

function operationRow(op) {
  const row = node("div", "", "bench-line");
  const name = node("div");
  const contract = op.compatibility === "compatible" ? "Built-in contract" : "Custom contract";
  name.append(node("b", op.operation), node("small", contract));
  const access = node("div");
  access.append(stateChip(op.enabled ? "enabled" : "disabled",op.enabled ? "Enabled" : "Disabled"),
    node("small", op.actors + (op.actors === 1 ? " actor granted access" : " actors granted access")));
  const limits = node("div");
  const {calls, window, concurrency, failures, cooldown} = op.limits;
  const show = value => value ?? "out of range";
  limits.append(node("span", show(calls) + " calls / " + show(window) + " s"),
    node("small", "Concurrency limit " + show(concurrency)));
  const health = node("div");
  health.append(node("span", "Health " + op.condition, "signal-" + tone(op.condition)),
    node("small", "Circuit " + op.circuit.replaceAll("_", " ") + " · " +
      show(failures) + " failures to open · " + show(cooldown) + " s cooldown"));
  row.append(name, access, limits, health);
  return row;
}

export function mountInstalled(el, request) {
  const panel = node("section", "", "panel");
  const head = node("div", "", "head");
  const intro = node("div");
  intro.append(node("h2", "Installed operations"),
    node("p", "Workspace manager snapshot. Health reflects prior calls. See Connect for the full catalog."));
  const refresh = node("button", "Refresh installation");
  refresh.type = "button";
  head.append(intro, refresh);
  const label = node("label", "Find installed operation", "pad");
  const query = node("input");
  query.type = "search";
  query.maxLength = 128;
  query.autocomplete = "off";
  label.append(query);
  const status = node("p", "", "pad");
  status.setAttribute("role", "status");
  const rows = node("div");
  panel.append(head, label, status, rows);
  el.append(panel);

  async function load() {
    if (refresh.getAttribute("aria-disabled") === "true") return;
    refresh.setAttribute("aria-disabled", "true");
    query.disabled = true;
    query.oninput = null;
    rows.replaceChildren();
    status.textContent = "Reading installation…";
    try {
      const report = await request();
      if (!panel.isConnected) return;
      refresh.textContent = "Refresh installation";
      if (report === null) {
        status.textContent = "No connector manager configured. Ask the workspace host to bind one.";
        return;
      }
      const {operations, revision, lab, truncated} = report;
      const source = (lab ? "Synthetic lab" : "Workspace manager") + " · Revision " + revision + " · ";
      if (!operations.length) {
        status.textContent = source + "No operations installed.";
        return;
      }
      query.oninput = () => {
        const term = query.value.trim().toLowerCase();
        const matches = operations.filter(op => op.operation.includes(term));
        status.textContent = source +
          (matches.length ? matches.length + " of " + operations.length + " operations" : "No matching operations.") +
          (truncated ? " · Only the first " + operations.length + " operations are searchable." : "");
        rows.replaceChildren(...matches.map(operationRow));
      };
      query.oninput();
      query.disabled = false;
    } catch {
      status.textContent = "Installation unavailable. Check workspace access and retry.";
      refresh.textContent = "Retry installation";
    } finally {
      refresh.removeAttribute("aria-disabled");
    }
  }
  refresh.onclick = load;
  load();
}
