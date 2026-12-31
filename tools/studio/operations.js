import { tone } from "./states.js";
// Only the current Studio session owns these controls. No browser persistence.
let selected;
let checking = false;
let errorsOnly = false;

export function resetOperations() {
  checking = false;
  selected = undefined;
  errorsOnly = false;
}

function node(tag, className, ...children) {
  const item = document.createElement(tag);
  item.className = className;
  item.append(...children);
  return item;
}

const box = (cls, ...children) => node("div", cls, ...children);
const label = (value) => node("small", "", value);
const strong = (value) => node("strong", "", value);
const count = (value) => value.toLocaleString("en-US");
const number = (n, noun) => count(n) + " " + noun + (n === 1 ? "" : "s");
const empty = (text) => node("p", "ops-row", text);
const time = (ms) => new Date(ms).toLocaleTimeString();
const spanClock = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  fractionalSecondDigits: 3,
});
const latency = (ms) => (ms == null ? "Unknown" : count(ms) + " ms");

function money(nano) {
  if (nano == null) return "Unknown";
  const units = BigInt(nano);
  const digits = String(units % 1000000000n).padStart(9, "0").replace(/0+$/, "");
  return "$" + count(units / 1000000000n) + "." + digits.padEnd(2, "0");
}

function panel(title, scope, ...items) {
  return node(
    "section",
    "panel ops-panel",
    box("head", node("h2", "", title), label(scope)),
    ...items,
  );
}

function incidents(data) {
  const open = data.incidents.filter((entry) => entry.severity !== "resolved");
  const rows = data.incidents.map((entry) => {
    const resolved = entry.severity === "resolved";
    const stale = !resolved && entry.last_ms < data.at;
    const tone = resolved ? "good" : entry.severity === "critical" ? "danger" : "amber";
    return box(
      "ops-row ops-incident",
      node("span", "chip " + tone, resolved ? "Resolved" : tone === "danger" ? "Critical" : "Warning"),
      box(
        "",
        strong(entry.summary),
        node("p", "", entry.action),
        label(entry.code + " · First seen " + new Date(entry.first_ms).toLocaleString() +
          " · " + (resolved ? "Resolved " : "Last seen ") +
          (stale ? new Date(entry.last_ms).toLocaleString() + " · Awaiting a fresh sample" : time(entry.last_ms))),
      ),
    );
  });
  if (!rows.length)
    rows.push(empty("No incidents reported in this monitoring session."));
  return panel("Incidents", count(open.length) + " open · This Studio process", ...rows);
}

function workspace(runtime) {
  if (!runtime)
    return panel("Workspace", "Runtime unavailable", empty("Agent and workflow counts are unavailable."));
  const { active, agents } = runtime;
  const states = [
    ["Running", runtime.running],
    ["Queued", runtime.queued],
    ["Awaiting approval", runtime.awaiting_approval],
    ["Needs reconciliation", runtime.needs_reconciliation],
    ["Failed", runtime.failed],
    ["Cancelled", runtime.cancelled],
    ["Succeeded", runtime.succeeded],
  ];
  return panel(
    "Workspace",
    "All retained runs",
    box(
      "ops-row ops-line",
      strong("Agent leases"),
      node("span", "", count(active) + " of " + count(agents) + " active"),
    ),
    node(
      "dl",
      "ops-row ops-counts",
      ...states.map(([state, total]) =>
        box("ops-line", node("dt", "", state), node("dd", total ? "signal-" + tone(state.toLowerCase().replaceAll(" ", "_")) : "", count(total))),
      ),
    ),
  );
}

function sources(data) {
  const names = { runtime: "Runtime", policy: "Policy", observe: "Observe" };
  const statuses = {
    ok: ["Available", "ops-ok"],
    recovered: ["Recovered", "ops-ok"],
    unavailable: ["Unavailable", "ops-bad"],
    disabled: ["Not connected", "sub"],
  };
  return panel(
    "Sources",
    "Sampled " + time(data.at) + " local",
    ...data.sources.map((source) => {
      const [status, tone] = statuses[source.status];
      const retry = source.retries === 1 ? "1 retry" : count(source.retries) + " retries";
      return box(
        "ops-row ops-line",
        box("", strong(names[source.name]), label(source.status === "disabled" ? "Optional" : latency(source.latency_ms) + " · " + retry)),
        node("span", tone, status),
      );
    }),
  );
}

function policy(nodes) {
  if (!nodes) return panel("Policy decisions", "Tenant", empty("Policy reporting is unavailable."));
  const entries = Object.entries(nodes);
  return panel(
    "Policy decisions",
    "Tenant · Retained decisions",
    entries.length
      ? node(
          "table",
          "ops-table",
          node("thead", "", node("tr", "", ...["Node", "Allowed", "Denied"].map((v) => node("th", "", v)))),
          node("tbody", "", ...entries.map(([name, item]) =>
            node("tr", "", node("th", "", name), node("td", "", count(item.allowed)), node("td", "", count(item.denied))),
          )),
        )
      : empty("No decisions retained."),
  );
}

function observe(data) {
  const o = data.observe;
  if (!o) {
    const disabled = data.sources.some((s) => s.name === "observe" && s.status === "disabled");
    return panel("Observe", disabled ? "Not connected" : "Unavailable",
      empty(disabled
        ? "Connect a workspace ledger to inspect traces, usage and capacity."
        : "The ledger could not be read. Refresh to check again."));
  }
  const values = [
    ["Events", count(o.events)],
    ["Errors", count(o.errors)],
    ["Retries", count(o.retries)],
    ["P95 latency", latency(o.p95_ms)],
    ["Tokens", o.tokens == null ? "Unknown" : count(BigInt(o.tokens))],
    ["Cost in USD", money(o.cost_nusd)],
  ];
  const meter = node("meter", "ops-meter");
  meter.setAttribute("aria-label", "Ledger records used");
  meter.max = o.capacity;
  meter.value = o.used;
  const forecast = o.minutes_left == null
    ? "Time to capacity unknown"
    : o.minutes_left === 0 ? "At capacity" : "Full in about " + number(o.minutes_left, "minute");
  return panel(
    "Observe",
    o.partial ? "Partial window" : "Last 15 minutes",
    node("dl", "ops-row ops-values", ...values.map(([name, value]) =>
      box("", node("dt", "", name), node("dd", "", value)),
    )),
    box("ops-row",
      box("ops-line", strong("Ledger capacity"), node("span", "", count(o.used) + " of " + count(o.capacity) + " records")),
      meter,
      label(o.partial ? forecast + " · Retention removed part of the last 15 minutes. Metrics cover retained events only." : forecast + " · Based on the last 15 minutes without pruning."),
    ),
  );
}

function control(text, key, click) {
  const button = node("button", "", text);
  button.type = "button";
  button.dataset.ops = key;
  button.onclick = click;
  return button;
}

function spanRow(span) {
  const link = {
    root: "Root span",
    linked: "Parent",
    cycle: "Cyclic parent",
    ambiguous: "Ambiguous parent",
    missing: "Missing parent",
  }[span.link];
  return node(
    "li",
    "ops-row ops-span",
    box("", strong(span.agent), label([span.workflow, span.kind].filter(Boolean).join(" · ")), label(spanClock.format(span.at))),
    box("", node("bdi", "", span.producer), label("Span " + span.id), label([link, span.parent].filter(Boolean).join(" "))),
    box("ops-result", node("strong", span.status === "error" ? "ops-bad" : "", span.status), label(latency(span.duration_ms))),
  );
}

function traces(o) {
  const list = box("ops-traces");
  const filters = box("ops-filters");
  filters.setAttribute("role", "group");
  filters.setAttribute("aria-label", "Filter traces");
  function draw() {
    for (const button of filters.children)
      button.setAttribute("aria-pressed", String((button.dataset.ops === "errors") === errorsOnly));
    const rows = o.traces.filter((trace) => !errorsOnly || trace.errors > 0);
    list.replaceChildren();
    if (!rows.length)
      list.append(empty(errorsOnly ? "No errors in the displayed traces." : "No traces in the retained window."));
    for (const [index, trace] of rows.entries()) {
      const expanded = selected === trace.id;
      const button = control("", "trace-" + trace.id, () => {
        selected = expanded ? undefined : trace.id;
        draw();
        restore(list, button.dataset.ops);
      });
      button.className = "ops-trigger";
      button.setAttribute("aria-label", "Trace " + trace.id);
      button.setAttribute("aria-expanded", String(expanded));
      const summary = label(number(trace.spans.length, "span") + (trace.truncated ? " shown" : ""));
      const errors = node("span", trace.errors ? "ops-bad" : "sub", number(trace.errors, "error"));
      summary.id = "ops-spans-" + index;
      errors.id = "ops-errors-" + index;
      button.setAttribute("aria-describedby", summary.id + " " + errors.id);
      button.append(node("code", "", trace.id), summary, errors);
      list.append(button);
      if (expanded) {
        if (trace.truncated)
          list.append(empty("Only part of this trace is shown. Parent spans may be outside this view."));
        list.append(node("ol", "ops-spans", ...trace.spans.map(spanRow)));
      }
    }
  }
  for (const [title, key] of [["All traces", "all"], ["Errors only", "errors"]]) {
    filters.append(control(title, key, () => {
      errorsOnly = key === "errors";
      draw();
    }));
  }
  draw();
  const section = panel("Traces", (o.traces_truncated ? "Latest 20 · " : "") + (o.partial ? "Partial window" : "Last 15 minutes"), list);
  section.firstChild.append(filters);
  return section;
}

function restore(root, key) {
  if (!key) return;
  const items = [...root.querySelectorAll("[data-ops]")];
  const match = items.find((el) => el.dataset.ops === key);
  (match || items[0] || document.querySelector("#refresh"))?.focus({ preventScroll: true });
}

function health(data) {
  const report = node("div", "ops-row");
  report.id = "health-checks";
  report.setAttribute("aria-live", "polite");
  function check() {
    checking=true;
    const runtime = data.runtime;
    const facts = [
      ["Agent leases", runtime ? count(runtime.active) + " active · " + count(runtime.agents - runtime.active) + " expired" : "Unavailable"],
      ["Runs needing reconciliation", runtime ? count(runtime.needs_reconciliation) : "Unavailable"],
      ["Open incidents", count(data.incidents.filter(i=>i.severity!=="resolved").length)],
      ...data.sources.map(s=>[s.name, s.status.replaceAll("_"," ") + " · " + count(s.retries) + " retries"]),
    ];
    report.replaceChildren(...facts.map(([name,value])=>box("ops-line",strong(name),node("span","",value))));
  }
  const run=control("Check health","health",check);
  if(checking)check();
  const result=panel("Service checks","Current sample · Refresh to sample again",report);
  result.firstChild.append(run);
  return result;
}

export function renderOperations(root, data, page) {
  const key = document.activeElement?.dataset.ops;
  const feed = box("ops-feed");
  const rail = box("ops-rail");
  if(page==="Observe"){
    feed.append(observe(data));
    rail.append(sources(data),incidents(data));
  }else{
    feed.append(incidents(data),observe(data));
    rail.append(health(data),workspace(data.runtime),sources(data),policy(data.nodes));
  }
  if (data.observe) feed.append(traces(data.observe));
  root.replaceChildren(box("ops-grid", feed, rail));
  restore(root, key);
}
