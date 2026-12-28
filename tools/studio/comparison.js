function node(tag, text = "", cls = "") {
  const item = document.createElement(tag);
  item.className = cls;
  item.textContent = text;
  return item;
}

function delta(a, b, partial, better = 1) {
  if (partial || a == null || b == null) return "—";
  const change = BigInt(b) - BigInt(a);
  const direction = Math.sign(Number(change)) * better;
  const signal = !change ? "neutral" : direction > 0 ? "good" : direction < 0 ? "danger" : "blue";
  return node("strong", (change > 0n ? "+" : "") + change, "signal-" + signal);
}

function table(label, headers, rows) {
  const grid = node("table");
  grid.setAttribute("aria-label", label);
  const head = grid.createTHead().insertRow();
  for (const title of headers) head.append(node("th", title));
  const body = grid.createTBody();
  for (const [name, ...values] of rows) {
    const row = body.insertRow();
    const key = node("th", name);
    key.scope = "row";
    row.append(key);
    values.forEach((value, i) => {
      const hint = node("small", headers[i + 1], "control-key");
      hint.setAttribute("aria-hidden", "true");
      row.insertCell().append(hint, value instanceof Node ? value : node("span", value ?? "—"));
    });
  }
  return grid;
}

function range(title, window) {
  const utc = ms => new Date(ms).toISOString().replace("T", " ").slice(0, 19);
  return title + " · " + utc(window.start_ms) + " to " + utc(window.end_ms) +
    " UTC" + (window.partial ? " · Partial" : "");
}

function coverage(value) {
  if (!value) return "No events";
  return value.scored + "/" + value.count + " scored · " +
    (value.quality_bp ?? "—") + " bp · " + value.errors + " errors";
}

function render(view, report) {
  const { previous, current, alerts } = report;
  const partial = previous.partial || current.partial;
  view.append(node("p", range("Previous", previous), "control-line"),
    node("p", range("Current", current), "control-line"));
  if (partial) view.append(node("p",
    "Retention limits these results. Changes and alerts require two complete windows.",
    "control-line control-warning"));
  if (!previous.count && !current.count)
    return "No events in either window. Check Observe ingestion and refresh.";
  const labels = {
    quality_drop: "Average quality fell. Review scores by agent and workflow.",
    quality_missing: "No current scores.",
    baseline_missing: "No previous scores.",
  };
  const metrics = {
    count: "Events", errors: "Errors", quality_bp: "Mean quality (bp)",
    scored: "Scored events", p95_ms: "P95 latency (ms)", timed: "Timed events",
    model_calls: "Model calls", usage_known: "Calls with usage",
    unpriced: "Unpriced calls", tokens: "Tokens", cost_nusd: "Cost (nanoUSD)",
  };
  // Counts and spending changes are informational without a target or budget.
  const better = { quality_bp: 1, errors: -1, unpriced: -1, p95_ms: -1 };
  const rows = Object.entries(metrics).map(([key, title]) => [
    title, previous[key], current[key], delta(previous[key], current[key], partial, better[key] ?? 0),
  ]);
  view.append(node("p", "100 basis points (bp) equal one percentage point. A dash means unavailable.",
    "control-line"), table("Window totals", ["Metric", "Previous", "Current", "Change"], rows));
  for (const [key, title] of [["agent", "Agents"], ["workflow", "Workflows"]]) {
    const groups = report[key];
    view.append(node("h3", title, "pad"));
    if (!groups.length) {
      view.append(node("p", "No " + key + " IDs recorded.", "control-line"));
      continue;
    }
    if (groups.length < report[key + "_total"]) view.append(node("p",
      "First " + groups.length + " of " + report[key + "_total"] + " by ID", "control-line"));
    view.append(table(title, ["ID", "Previous", "Current", "Quality change (bp)"],
      groups.map(({ name, previous: a, current: b }) => [
        name, coverage(a), coverage(b), delta(a?.quality_bp, b?.quality_bp, partial),
      ])));
  }
  return alerts.map(code => labels[code]).join(" ") ||
    (partial ? "Partial results" : "Average quality held steady or improved.");
}

export function mountComparison(el, request) {
  const panel = node("section", "", "panel control-view");
  const head = node("div", "", "head");
  const intro = node("div");
  intro.append(node("h2", "Observe comparison"), node("p", "Two consecutive 15-minute windows"));
  const refresh = node("button", "Refresh comparison");
  refresh.type = "button";
  head.append(intro, refresh);
  const status = node("p", "", "pad");
  status.setAttribute("role", "status");
  const view = node("div");
  panel.append(head, status, view);
  el.append(panel);
  async function load() {
    if (refresh.hasAttribute("aria-disabled")) return;
    refresh.setAttribute("aria-disabled", "true");
    status.textContent = "Reading Observe windows…";
    view.replaceChildren();
    try {
      const report = await request();
      status.textContent = report ? render(view, report) :
        "Observe is not connected. Ask a workspace administrator to attach a ledger.";
      refresh.textContent = "Refresh comparison";
    } catch {
      view.replaceChildren();
      status.textContent = "Comparison unavailable. Check Observe access and retry.";
      refresh.textContent = "Retry comparison";
    } finally {
      refresh.removeAttribute("aria-disabled");
    }
  }
  refresh.onclick = load;
  load();
}
