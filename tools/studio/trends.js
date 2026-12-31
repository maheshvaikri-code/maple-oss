// Keep exact values in the table. Only bar heights need floating point.
const metrics = {
  quality_bp: "Mean quality (%)",
  p95_ms: "P95 latency (ms)",
  tokens: "Tokens",
  cost_nusd: "Cost (nanoUSD)",
};

function node(tag, text = "", cls = "") {
  const item = document.createElement(tag);
  item.className = cls;
  item.textContent = text;
  return item;
}

function field(parent, title, options) {
  const label = node("label", title);
  const input = node(options ? "select" : "input");
  if (options) {
    for (const [key, name] of Object.entries(options)) input.add(new Option(name, key));
  } else {
    input.maxLength = 96;
    input.pattern = "[A-Za-z0-9][A-Za-z0-9_.:\\-]{0,95}";
    input.placeholder = "All";
    input.autocomplete = "off";
  }
  label.append(input);
  parent.append(label);
  return input;
}

function utc(ms) {
  return new Date(ms).toISOString().slice(0, 19).replace("T", " ");
}

function display(key, value) {
  if (value == null) return "—";
  return key === "quality_bp" ? (value / 100).toFixed(2) : BigInt(value).toLocaleString("en-US");
}

function chart(parent, buckets, key) {
  const values = buckets.map(b => b[key]);
  const peak = values.reduce((best, v) =>
    v != null && (best == null || BigInt(v) > BigInt(best)) ? v : best, null);
  parent.replaceChildren();
  if (peak == null) {
    parent.append(node("p", "No values for this metric. Check coverage below."));
    return;
  }
  const ceiling = key === "quality_bp" ? 10000 : peak;
  parent.append(node("p", metrics[key] + " · 0 to " + display(key, ceiling) +
    " · Gaps mean unavailable. A line at the base means zero."));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.style.width = "100%";
  svg.style.height = "7rem";
  svg.setAttribute("aria-hidden", "true");
  const step = 100 / buckets.length;
  function bar(x, height, fill) {
    const rect = document.createElementNS(svg.namespaceURI, "rect");
    rect.setAttribute("x", x + "%");
    rect.setAttribute("width", step * 0.8 + "%");
    rect.setAttribute("y", 100 - height + "%");
    rect.setAttribute("height", height + "%");
    rect.setAttribute("fill", fill);
    svg.append(rect);
  }
  values.forEach((value, i) => {
    const x = (i + 0.1) * step;
    bar(x, 100, "var(--bg)");
    if (value != null) {
      const fraction = Number(value) / (Number(ceiling) || 1);
      bar(x, fraction ? Math.max(3, 100 * fraction) : 1.5, "var(--blue)");
    }
  });
  const ends = node("div", "", "head");
  const first = utc(buckets[0].start_ms);
  const last = utc(buckets.at(-1).end_ms);
  const label = time => first.slice(0, 10) === last.slice(0, 10) ? time.slice(11) : time.slice(5, 16);
  ends.append(node("small", label(first)), node("small", label(last)));
  parent.append(svg, ends);
}

function table({total, buckets}) {
  const grid = node("table");
  grid.setAttribute("aria-label", "Observe trends and coverage");
  const head = grid.createTHead().insertRow();
  const labels = ["End (UTC)", "Events", ...Object.values(metrics)];
  for (const title of labels) head.append(node("th", title));
  const body = grid.createTBody();
  for (const b of [total, ...buckets]) {
    const row = body.insertRow();
    const title = node("th", b === total ? "Full range" : utc(b.end_ms));
    title.scope = "row";
    if (b.partial) title.append(node("small", "Partial", "control-warning"));
    row.append(title);
    const coverage = [
      b.errors + " errors", b.scored + "/" + b.count + " scored",
      b.timed + "/" + b.count + " timed",
      b.usage_known + "/" + b.model_calls + " metered",
      (b.model_calls - b.unpriced) + "/" + b.model_calls + " priced",
    ];
    ["count", ...Object.keys(metrics)].forEach((key, i) => {
      const hint = node("small", labels[i + 1], "control-key");
      hint.setAttribute("aria-hidden", "true");
      const amount = node("span", display(key, b[key]));
      amount.append(node("small", coverage[i]));
      row.insertCell().append(hint, amount);
    });
  }
  return grid;
}

function render(view, report, metric, plot) {
  const { total, buckets, floor_ms } = report;
  if (total.partial) view.append(node("p", "Partial history. Observe retains events from " +
    utc(floor_ms) + " UTC. Counts include only retained events.", "control-line control-warning"));
  if (!total.count) return "No matching events. Widen the range or clear the filters.";
  const range = node("div", "", "pad");
  metric.onchange = () => chart(range, buckets, metric.value);
  metric.onchange();
  view.append(plot, range, node("p",
    "A dash means unavailable. Token and cost totals require coverage of every model call.",
    "control-line"), table(report));
  const minutes = (buckets[0].end_ms - total.start_ms) / 60000;
  const interval = minutes === 1440 ? "daily" : minutes === 60 ? "hourly" : "5-minute";
  return total.count + " retained events · " + buckets.length + " " + interval + " intervals · UTC";
}

export function mountTrends(el, request, initialMetric = "quality_bp") {
  const panel = node("section", "", "panel control-view");
  const form = node("form", "", "bench-line");
  const range = field(form, "Time range", {
    "1h": "Last hour", "24h": "Last 24 hours", "7d": "Last 7 days", "30d": "Last 30 days",
  });
  const agent = field(form, "Agent ID");
  const workflow = field(form, "Workflow ID");
  const submit = node("button", "Apply filters");
  form.append(submit);
  const status = node("p", "", "pad");
  status.setAttribute("role", "status");
  const view = node("div");
  const plot = node("div", "", "control-line");
  const metric = field(plot, "Chart metric", metrics);
  metric.value = initialMetric;
  panel.append(node("h2", "Observe trends", "pad"), form, status, view);
  el.append(panel);

  let revision = 0;
  form.oninput = () => {
    revision++;
    view.replaceChildren();
    submit.removeAttribute("aria-disabled");
    submit.textContent = "Apply filters";
    status.textContent = "Apply filters to update trends.";
  };
  async function load(event) {
    event?.preventDefault();
    if (submit.hasAttribute("aria-disabled")) return;
    const version = ++revision;
    const query = {range: range.value};
    if (agent.value) query.agent = agent.value;
    if (workflow.value) query.workflow = workflow.value;
    submit.setAttribute("aria-disabled", "true");
    status.textContent = "Reading Observe history…";
    view.replaceChildren();
    try {
      const report = await request(query);
      if (version !== revision || !panel.isConnected) return;
      status.textContent = report ? render(view, report, metric, plot) :
        "Observe is not connected. Ask a workspace administrator to attach a ledger.";
      submit.textContent = "Apply filters";
    } catch {
      if (version !== revision) return;
      view.replaceChildren();
      status.textContent = "Trends unavailable. Check Observe access and retry.";
      submit.textContent = "Retry trends";
    } finally {
      if (version === revision) submit.removeAttribute("aria-disabled");
    }
  }
  form.onsubmit = load;
  load();
}
