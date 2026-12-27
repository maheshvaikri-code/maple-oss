// Studio owns transport, refresh and error reporting. Keep selection in this view only.
function node(tag, cls, ...children) {
  const el = document.createElement(tag);
  el.className = cls;
  el.append(...children);
  return el;
}

const box = (cls, ...children) => node("div", cls, ...children);
const note = (text) => node("small", "", text);
const unknown = "Unknown";
const time = (ms) => new Date(ms).toISOString().slice(5, 19).replace("T", " ");
const percent = (bp) => bp == null ? unknown : (bp / 100).toFixed(2) + "%";
const count = (n) => n == null ? unknown : BigInt(n).toLocaleString("en-US");
const status = (text, tone) => node("strong", "control-" + tone, text);

function cost(nano) {
  if (nano == null) return unknown;
  const digits = String(nano).padStart(10, "0");
  return "$" + count(digits.slice(0, -9)) + "." + digits.slice(-9).replace(/0+$/, "").padEnd(2, "0");
}

function button(label, action) {
  const el = node("button", "", label);
  el.type = "button";
  el.dataset.control = label;
  el.onclick = action;
  return el;
}

function panel(title, subtitle, ...content) {
  return node("section", "panel", box("head", node("h2", "", title), note(subtitle)), ...content);
}

function table(name, labels, rows) {
  const headings = labels.map((label) => node("th", "", label));
  const body = rows.map((row) => node("tr", "", ...row.map((value, i) => {
    const cell = node(i ? "td" : "th", "", value);
    const key = node("span", "control-key", labels[i]);
    key.setAttribute("aria-hidden", "true");
    cell.prepend(key);
    return cell;
  })));
  const grid = node("table", "", node("thead", "", node("tr", "", ...headings)), node("tbody", "", ...body));
  grid.setAttribute("aria-label", name);
  const frame = box("control-table", grid);
  if (rows.length > 6) {
    frame.tabIndex = 0;
    frame.dataset.control = name;
    frame.setAttribute("role", "region");
    frame.setAttribute("aria-label", name);
  }
  return frame;
}

function target(bp, result) {
  return box("", percent(bp), status(result, result));
}

function health(point) {
  if (!point) return unknown;
  return point.healthy ? status("Available", "met") : status("Unavailable", "critical");
}

function freshness(point, at) {
  if (!point) return note("No sample");
  const age = at - point.at;
  const label = note(time(point.at));
  function stale() {
    label.prepend(status("Stale", "warning"));
  }
  if (age > 120000) stale();
  else label.staleTimer = setTimeout(stale, 120001 - age);
  return label;
}

function comparison({ clusters, local, at }) {
  const rows = clusters.map(({ name, latest, metrics, rules, open }) => {
    const { samples, missing, availability_bp, budget_ms, slo, sla } = metrics;
    const budget = budget_ms == null ? unknown :
      budget_ms.toLocaleString("en-US", { signDisplay: "always" }) + " ms";
    return [
      box("", node("bdi", "", name), note(name === local ? "Local" : "Peer")),
      box("", health(latest), freshness(latest, at)),
      box("", percent(availability_bp), note(count(samples) + " sampled · " + count(missing) + " missing")),
      target(rules.slo_bp, slo),
      target(rules.sla_bp, sla),
      status(budget, budget_ms < 0 ? "critical" : "plain"),
      count(open.length),
    ];
  });
  return panel("Cluster comparison", "Last 24 hours · All times UTC",
    rows.length ? table("Cluster comparison",
      ["Cluster", "Latest check", "Availability", "SLO", "SLA", "SLO budget", "Open"], rows)
      : box("foot", "No clusters registered."),
    box("foot", note("Availability requires both runtime and policy. Only sampled minutes count toward targets and budget.")));
}

function confirmPause(trigger, name, body, send) {
  const verb = body.op[0].toUpperCase() + body.op.slice(1);
  const title = verb + " a 15-minute pause on " + name + "?";
  const dialog = node("dialog", "", node("h2", "", title),
    node("p", "", body.op === "reject" ? "Warning reminders will continue." :
      "Approval pauses repeated warnings only. Critical alerts and incident changes still reach the local outbox."));
  dialog.setAttribute("aria-label", title);
  const cancel = button("Cancel", () => dialog.close());
  const submit = button("Confirm", async () => {
    dialog.close();
    trigger.focus();
    trigger.setAttribute("aria-disabled", "true");
    try {
      await send(body);
    } finally {
      trigger.removeAttribute("aria-disabled");
    }
  });
  submit.className = "primary";
  dialog.append(box("actions", cancel, submit));
  dialog.onclose = () => dialog.remove();
  trigger.closest(".control-view").append(dialog);
  dialog.showModal();
}

function reminders(cluster, { role, at, send }) {
  const { muted_until, pending, open, name } = cluster;
  const row = box("foot");
  row.tabIndex = -1;
  row.dataset.control = "reminders";
  function action(label, body) {
    return button(label, ({ currentTarget }) => {
      if (!row.closest('[aria-busy="true"]') && !row.querySelector("[aria-disabled]")) confirmPause(currentTarget, name, body, send);
    });
  }
  if (muted_until > at) {
    row.append(status("Warning reminders paused until " + time(muted_until), "warning"));
  } else if (pending && pending.expires > at) {
    row.append("Pending review · Expires " + time(pending.expires));
    if (role === "reviewer") row.append(box("actions",
      action("Reject", { op: "reject", id: pending.id }),
      action("Approve", { op: "approve", id: pending.id })));
  } else {
    row.append(note("Warnings repeat every 5 minutes. A 15-minute pause requires an independent reviewer."));
    if (role === "author" && open.some((item) => item.severity === "warning"))
      row.append(action("Request pause", { op: "request" }));
  }
  return row;
}

function incidents(data, send) {
  const section = panel("Open incidents", "Only the local cluster accepts changes");
  for (const cluster of data.clusters) {
    const { name, rules, open } = cluster;
    section.append(box("foot", node("h3", "", name),
      note("Thresholds · Queue " + rules.queue + " · Errors " + rules.errors + " · " + rules.capacity + "% capacity")));
    if (!open.length) section.append(box("control-line", note("No open incidents.")));
    for (const { code, severity, since } of open)
      section.append(box("control-line", status(severity, severity), node("code", "", code), note("Since " + time(since))));
    if (name === data.local) section.append(reminders(cluster, { role: data.role, at: data.at, send }));
  }
  return section;
}

function snapshots(clusters) {
  const rows = clusters.flatMap(({ name, metrics }) =>
    metrics.history.map((point) => ({ name, point })));
  rows.sort((a, b) => b.point.at - a.point.at);
  return panel("Hourly snapshots", "Latest sample per hour · Last 24 hours",
    rows.length ? table("Hourly snapshots",
      ["Cluster", "Time", "Health", "Queued", "Active", "Errors", "Tokens", "Cost (USD)"],
      rows.map(({ name, point }) => [
        name, time(point.at), health(point), count(point.queued), count(point.active),
        count(point.errors), count(point.tokens), cost(point.cost_nusd),
      ])) : box("foot", "No samples in the last 24 hours."),
    box("foot", note("Errors, tokens and cost cover each sample’s preceding 15 minutes. Windows may overlap. Unknown means incomplete or unavailable data.")));
}

function download(outbox) {
  const link = document.createElement("a");
  link.download = "maple-notifications.json";
  link.href = URL.createObjectURL(new Blob([JSON.stringify(outbox, null, 2)], { type: "application/json" }));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}

function journal(title, entries, exportable = false) {
  const section = panel(title, entries.length + " retained · Newest first",
    entries.length ? table(title, ["Cluster", "Time", "Code", "Status"],
      entries.map(({ cluster, at, code, status }) => [cluster, time(at), node("code", "", code), status]))
      : box("foot", "No entries yet."));
  if (exportable) section.firstChild.append(button("Download JSON", () => download(entries)));
  return section;
}

/** Render the scoped journal. The caller refreshes after each command and reports failures. */
export function renderControl(root, data, send) {
  const focused = root.contains(document.activeElement) && document.activeElement.dataset.control;
  const positions = new Map([...root.querySelectorAll(".control-table")].map(el => [el.dataset.control, el.scrollTop]));
  const view = box("control-view", comparison(data));
  if (data.clusters.length) view.append(incidents(data, send), snapshots(data.clusters));
  view.append(journal("Incident activity", data.events), journal("Local notifications", data.outbox, true));
  for (const label of root.querySelectorAll(".control-view small")) clearTimeout(label.staleTimer);
  root.replaceChildren(view);
  for (const frame of view.querySelectorAll(".control-table")) frame.scrollTop = positions.get(frame.dataset.control) || 0;
  if (focused) {
    const target = [...view.querySelectorAll("[data-control]")].find(el => el.dataset.control === focused);
    (target || view.querySelector('[data-control="reminders"]') || view.querySelector("button")).focus({ preventScroll: true });
  }
}
