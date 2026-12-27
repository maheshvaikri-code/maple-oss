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
  const detail = body.op === "reject" ? "Warning reminders will continue." :
    "Approval pauses repeated warnings only. Critical alerts and incident changes still reach the local outbox.";
  confirmChange(trigger, title, detail, body, send);
}

function confirmChange(trigger, title, detail, body, send) {
  const dialog = node("dialog", "", node("h2", "", title), node("p", "", detail));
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

function jobCounts(report, keys) {
  const counts = node("dl", "scheduler-counts");
  for (const key of keys) {
    const label = key[0].toUpperCase() + key.slice(1);
    const attention = report[key] > 0 && (key === "failed" || key === "quarantined");
    counts.append(box("", node("dt", "", label), node("dd", attention ? "control-critical" : "", count(report[key]))));
  }
  return counts;
}

function schedulerPanel({ scheduler, role }, send) {
  const { version, paused, pending, revision } = scheduler;
  const next = paused ? "resume" : "pause";
  const effect = paused ? "Resuming lets queued jobs start again." :
    "Pausing blocks new starts. Jobs already in flight can finish.";
  const state = status(paused ? "Admission paused" : "Admission open", paused ? "warning" : "met");
  const counts = jobCounts(scheduler, ["queued", "running", "done", "failed", "quarantined"]);
  const summary = box("scheduler-summary", state, note(effect));
  if (pending) summary.append(note("Awaiting review to " + pending + ". Requests expire after 2 minutes."));
  const row = box("foot", summary);
  const section = panel("Job scheduler", "Batch revision " + count(revision), counts, row);
  section.tabIndex = -1;
  section.dataset.control = "scheduler";
  section.setAttribute("aria-label", "Job scheduler");

  function action(label, op, detail) {
    const trigger = button(label, () => {
      if (section.closest('[aria-busy="true"]') || section.querySelector("[aria-disabled]")) return;
      confirmChange(trigger, label + " for this batch?", detail, { op, version }, send);
    });
    trigger.dataset.control = "scheduler-" + op;
    return trigger;
  }
  if (!pending && role === "author") {
    row.append(action("Request scheduler " + next, "pool_request",
      "A separate reviewer must approve within 2 minutes. " + effect));
  } else if (pending && role === "reviewer") {
    row.append(box("actions",
      action("Reject " + pending, "pool_reject", paused ? "Admission will stay paused." : "Admission will stay open."),
      action("Approve " + pending, "pool_approve", effect)));
  }
  return section;
}

const lifecycleActions = {
  pause: ["job pause", "Pausing blocks new work. Jobs already in flight can finish."],
  resume: ["job resumption", "Resuming lets a controller start queued jobs again."],
  rotate: ["credential rotation", "The staged credential replaces the current one. The current controller loses access immediately."],
  revoke: ["credential revocation", "The current controller loses access immediately. A new credential must be approved before work can restart."],
};

function lifecycleEvent(action) {
  if (action === "stage") return "Replacement credential staged";
  const [decision, change] = action.split("_");
  const verb = { request: "requested", approve: "approved", reject: "rejected", expire: "request expired" }[decision];
  const label = lifecycleActions[change]?.[0];
  return label && verb ? label[0].toUpperCase() + label.slice(1) + " " + verb : unknown;
}

function lifecyclePanel({ lifecycle, role }, send) {
  const { version, paused, revoked, staged, pending, generation, live, epoch, events } = lifecycle;
  const counts = jobCounts(lifecycle, ["queued", "running", "done", "failed"]);
  const section = panel("Agent lifecycle",
    (live ? "Controller active" : "No active controller") + " · Epoch " + count(epoch), counts);
  section.tabIndex = -1;
  section.dataset.control = "lifecycle";
  section.setAttribute("aria-label", "Agent lifecycle");

  function action(verb, change, op) {
    const [subject, effect] = lifecycleActions[change];
    const label = verb + " " + subject;
    const trigger = button(label, () => {
      if (section.closest('[aria-busy="true"]') || section.querySelector("[aria-disabled]")) return;
      const detail = op === "reject" ? "The current settings will stay in effect." :
        op === "approve" ? effect : "A separate reviewer must approve within 2 minutes. " + effect;
      confirmChange(trigger, label + " for this agent pool?", detail, { op: "life_" + op, version }, send);
    });
    trigger.dataset.control = "lifecycle-" + op;
    return trigger;
  }

  const jobs = box("foot", status(paused ? "Job admission paused" : "Job admission open", paused ? "warning" : "met"));
  const credentials = box("foot", box("scheduler-summary",
    status("Credential " + (revoked ? "revoked" : "active") + " · Generation " + count(generation), revoked ? "critical" : "plain"),
    note(staged ? "Replacement credential staged" : "No replacement staged")));
  if (!pending && role === "author") {
    const next = paused ? "resume" : "pause";
    jobs.append(action("Request", next, next));
    const actions = box("actions");
    if (staged) actions.append(action("Request", "rotate", "rotate"));
    if (!revoked) actions.append(action("Request", "revoke", "revoke"));
    if (actions.childElementCount) credentials.append(actions);
  }
  section.append(jobs, credentials);
  if (pending) {
    const review = box("foot", box("scheduler-summary",
      status("Awaiting review · " + lifecycleActions[pending][0], "warning"),
      note("Requests expire after 2 minutes.")));
    if (role === "reviewer") review.append(box("actions",
      action("Reject", pending, "reject"), action("Approve", pending, "approve")));
    section.append(review);
  }
  section.append(box("foot", node("h3", "", "Administrative events"), note("Latest 20 · Newest first")),
    events.length ? table("Administrative events", ["Action", "Time (UTC)", "Version"],
      events.map(event => [lifecycleEvent(event.action), time(event.at), count(event.version)]))
      : box("control-line", note("No administrative events yet.")));
  return section;
}

function deliveryPanel({ local, role, delivery }, send) {
  const { counts, dead } = delivery;
  const section = panel("Notification delivery", local + " · Local HTTPS",
    box("foot", note(count(counts.queued) + " queued · " + count(counts.inflight) +
      " in flight · " + count(counts.dead) + " quarantined")));
  section.tabIndex = -1;
  section.dataset.control = "delivery";
  if (!dead.length) return section;
  const list = box("delivery-list");
  for (const entry of dead) {
    const row = box("control-line", node("code", "", entry.code),
      status(entry.status, entry.status), note("ID " + entry.id));
    const actions = box("actions");
    function action(label, op) {
      const trigger = button(label, () => {
        if (row.closest('[aria-busy="true"]') || row.querySelector("[aria-disabled]")) return;
        const body = { op, id: entry.pending?.id || entry.id };
        const detail = op === "deny" ? "This notification will stay in quarantine." :
          "Approval releases one cycle of up to three attempts with the same notification ID. Check the receiver for earlier delivery first.";
        confirmChange(trigger, label + " for " + local + "?", entry.code + " · " + entry.id + ". " + detail, body, send);
      });
      trigger.dataset.control = "delivery-" + op + entry.id;
      actions.append(trigger);
    }
    if (entry.pending) {
      row.append(note("Awaiting review until " + time(entry.pending.expires) + " UTC"));
      if (role === "reviewer") {
        action("Reject retry", "deny");
        action("Approve retry", "allow");
      }
    } else if (role === "author") action("Request retry", "requeue");
    if (actions.childElementCount) row.append(actions);
    list.append(row);
  }
  if (dead.length > 5) {
    list.tabIndex = 0;
    list.setAttribute("role", "region");
    list.setAttribute("aria-label", "Quarantined notifications");
  }
  section.append(list);
  return section;
}

/** Render the scoped journal. The caller refreshes after each command and reports failures. */
export function renderControl(root, data, send) {
  const focused = root.contains(document.activeElement) && document.activeElement.dataset.control;
  const positions = new Map([...root.querySelectorAll(".control-table")].map(el => [el.dataset.control, el.scrollTop]));
  const view = box("control-view", comparison(data));
  if (data.scheduler) view.append(schedulerPanel(data, send));
  if (data.lifecycle) view.append(lifecyclePanel(data, send));
  if (data.clusters.length) view.append(incidents(data, send), snapshots(data.clusters));
  if (data.delivery) view.append(deliveryPanel(data, send));
  view.append(journal("Incident activity", data.events), journal("Local notifications", data.outbox, true));
  for (const label of root.querySelectorAll(".control-view small")) clearTimeout(label.staleTimer);
  root.replaceChildren(view);
  for (const frame of view.querySelectorAll(".control-table")) frame.scrollTop = positions.get(frame.dataset.control) || 0;
  if (focused) {
    const target = [...view.querySelectorAll("[data-control]")].find(el => el.dataset.control === focused);
    const fallback = ["delivery", "scheduler", "lifecycle"].find(key => focused.startsWith(key + "-")) || "reminders";
    (target || view.querySelector('[data-control="' + fallback + '"]') || view.querySelector("button")).focus({ preventScroll: true });
  }
}
