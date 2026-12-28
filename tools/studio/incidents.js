import { stateChip } from "./states.js";
// A run can change while this view is open. Every inspection reads fresh evidence.
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

function button(label, action) {
  const el = node("button", label);
  el.type = "button";
  el.onclick = action;
  return el;
}

function line(label, note, ...cells) {
  const row = node("div", undefined, "bench-line");
  const key = node("div");
  key.append(node("b", label), node("small", note));
  row.append(key, ...cells);
  return row;
}

const state = value => value.replaceAll("_", " ");
const time = at => node("time", new Date(at).toLocaleString());
const section = text => node("h3", text, "pad");

function evidence(view, run) {
  view.append(line(run.workflow + " v" + run.version, run.id, stateChip(run.state)),
    section("Recovery guidance"), node("p", run.guidance, "bench-line"),
    section("Tasks" + (run.moreTasks ? " · Latest 100 shown" : "")));
  if (!run.tasks.length) view.append(node("p", "Task evidence unavailable.", "bench-line"));
  for (const task of run.tasks) {
    view.append(line(task.name, "Stage " + (task.stage + 1) + " · " + task.state,
      node("span", task.agent ? "Agent " + task.agent : "No assigned agent"),
      node("span", "Generation " + task.generation),
      node("span", task.node ? "Configured node " + task.node : "Node link unavailable")));
  }
  const item = run.case;
  view.append(section("Evaluation and Observe"),
    line("Evaluation", item ? item.name + " · " + item.worker : "No linked case",
      item ? stateChip(item.passed ? "passed" : "failed", item.passed ? "Passed" : "Failed") : node("span","Unavailable","signal-neutral")));
  if (!run.observed?.events.length) {
    view.append(line("Observe", run.observed ? "No matching events" : "Source unavailable"));
  } else {
    if (run.observed.more) view.append(node("p", "Latest 100 observations shown.", "pad"));
    for (const event of run.observed.events) {
      view.append(line("Observe · " + event.kind, event.agent + " · " + event.status,
        node("span", event.score === null ? "No score" : event.score / 100 + "%"),
        node("span", event.duration === null ? "No timing" : event.duration + " ms"),
        time(event.at)));
    }
  }
  const log = node("details");
  log.append(node("summary", run.more ? "Latest 100 revisions" : "Run revisions", "pad"));
  for (const event of run.events)
    log.append(line(state(event.kind), "Revision " + event.revision, time(event.at)));
  view.append(log);
}

export function mountIncidents(el, request, initialId) {
  async function load(id, returnTo, moveFocus = true) {
    const view = node("section", undefined, "panel incidents");
    const head = node("div", undefined, "head");
    const title = node("h2", id ? "Run evidence" : "Incident queue");
    title.tabIndex = -1;
    const status = node("p", id ? "Reading run evidence…" : "Reading incidents…");
    status.setAttribute("role", "status");
    const intro = node("div");
    intro.append(title, status);
    head.append(intro);
    if (id) head.append(button("Back to incidents", () => load(undefined, id)));
    view.append(head);
    el.replaceChildren(view);
    if (moveFocus) title.focus();

    let report;
    try {
      report = await request(id ? { id } : {});
    } catch {
      if (!view.isConnected) return;
      status.textContent = "Could not read the latest evidence. Check reporting access and retry.";
      head.append(button("Retry", () => load(id, returnTo)));
      return;
    }
    if (!view.isConnected) return;
    if (!report) {
      status.textContent = id ? "Run unavailable in this workspace." : "Incident source unavailable.";
      head.append(button("Retry", () => load(id, returnTo)));
      return;
    }
    status.textContent = report.workspace + " · Read only";
    if (id) {
      evidence(view, report);
      return;
    }
    head.append(button("Refresh incidents", () => load()));
    if (!report.runs.length) status.textContent += " · No uncertain, pending approval or failed runs.";
    if (report.more) status.textContent += " · Latest 50 per state. See Run history for older runs.";
    for (const run of report.runs) {
      const inspect = button("Inspect incident", () => load(run.id));
      inspect.setAttribute("aria-label", "Inspect incident " + run.workflow + " " + run.id);
      view.append(line(run.workflow + " v" + run.version, run.id, stateChip(run.state),
        time(run.created), inspect));
      if (run.id === returnTo && document.activeElement === title) inspect.focus();
    }
  }
  load(initialId, undefined, Boolean(initialId));
}
