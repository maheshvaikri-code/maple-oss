import { stateChip } from "./states.js";

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function disclosure(title) {
  const details = node("details");
  details.append(node("summary", title));
  return details;
}

function actions(release, releases, runs, send) {
  const {
    version,
    revision,
    fingerprint,
    running,
    admitting,
    starts,
    startLimit,
  } = release;
  const section = disclosure("Manage worker");
  const form = node("form", "", "actions");
  const label = node("label", "Action");
  const select = node("select");
  const hint = node("p");
  const commands = [];
  function add(op, title, note, fields = {}) {
    select.add(new Option(title, String(commands.length)));
    commands.push({ op: "control-" + op, note, fields });
  }
  if (admitting)
    add(
      "disable",
      "Disable submissions",
      "Existing runs continue on this version.",
    );
  else if (running)
    add("enable", "Enable submissions", "Accept new runs on this version.");
  if (running && starts < startLimit)
    add(
      "pause",
      "Pause worker",
      "Stop after the current transition. This pauses every run and blocks submissions on this version.",
    );
  if (starts < startLimit)
    add(
      running ? "replace" : "resume",
      running ? "Replace worker" : "Resume worker",
      "Continue from PostgreSQL after any outstanding lease expires. Uncertain effects require reconciliation.",
    );
  for (const older of releases) {
    if (
      older.version >= version ||
      older.state !== "approved" ||
      older.name !== release.name ||
      !older.running ||
      !admitting
    )
      continue;
    add(
      "rollback",
      "Roll back to v" + older.version,
      "Close v" +
        version +
        " to submissions and enable v" +
        older.version +
        ". Existing runs keep their original version.",
      { target: older.version, targetRevision: older.revision },
    );
  }
  if (
    !admitting &&
    runs.every((r) => ["failed", "completed", "resolved"].includes(r.state))
  )
    add(
      "retire",
      "Retire version",
      "Permanently retire v" +
        version +
        " in this lab. Its run history stays available.",
    );
  for (const { runId, state } of runs) {
    if (state === "leased")
      add(
        "sweep",
        "Check expired work · " + runId,
        "Only expired leases with outstanding effects can move to reconciliation.",
        { runId },
      );
    if (state === "needs_reconciliation")
      add(
        "resolve",
        "Resolve · " + runId,
        "Verify the outcome first. This closes the run without repeating the effect.",
        { runId },
      );
  }
  if (!commands.length)
    return node("p", "Worker start limit reached. Start a new lab.");
  label.append(select);
  const reference = node("label", "Evidence reference");
  const evidence = node("input");
  evidence.maxLength = 128;
  reference.append(evidence);
  const credential = node("label", "Worker approval key");
  const key = node("input");
  key.type = "password";
  key.autocomplete = "off";
  key.required = true;
  credential.append(key);
  const submit = node("button", "", "primary");
  select.onchange = () => {
    const command = commands[select.selectedIndex];
    hint.textContent = command.note;
    reference.hidden = command.op !== "control-resolve";
    evidence.required = !reference.hidden;
    key.value = "";
    submit.textContent = select.selectedOptions[0].text.split(" · ")[0];
  };
  select.onchange();
  form.append(label, reference, credential, submit);
  form.onsubmit = (event) => {
    event.preventDefault();
    const { op, fields } = commands[select.selectedIndex];
    const body = {
      op,
      version,
      revision,
      fingerprint,
      key: key.value,
      ...fields,
    };
    if (!reference.hidden) body.evidence = evidence.value;
    key.value = "";
    send(body);
  };
  section.append(
    node("p", "Use the graph approval key for each change."),
    hint,
    form,
  );
  return section;
}

function evaluation({ name, version, state, evidence }) {
  const article = node("article");
  const title = node("div", "", "actions");
  title.append(node("h3", name + " · v" + version), stateChip(state));
  article.append(title);
  if (!evidence) {
    article.append(node("p", "No component suite attached to this release."));
    return article;
  }
  article.append(
    node("p", evidence.cases + " cases · " + evidence.covered.length +
      " of " + evidence.total + " nodes covered"),
    node("p", "Covered nodes · " + evidence.covered.join(", ")),
    node("code", "Suite digest " + evidence.digest),
  );
  return article;
}

function worker(release, overview, reviewer, send) {
  const {
    name,
    version,
    state,
    admitting,
    running,
    starts,
    startLimit,
    evidence,
  } = release;
  const article = node("article");
  const title = node("div", "", "actions");
  title.append(node("h3", name + " · v" + version), stateChip(state));
  article.append(title);
  if (evidence) {
    const audit = disclosure(
      "Component suite · " +
        evidence.cases +
        " cases · " +
        evidence.covered.length +
        " of " +
        evidence.total +
        " nodes covered",
    );
    for (const binding of evidence.bindings)
      audit.append(
        node(
          "p",
          binding.node +
            " · " +
            binding.kind +
            (binding.id ? " · " + binding.id + " v" + binding.version : ""),
        ),
      );
    audit.append(node("code", "Suite digest " + evidence.digest));
    article.append(audit);
  }
  const runs = overview.runs.filter((r) => r.capability === release.capability);
  if (state === "approved") {
    const open = running && admitting;
    article.append(
      node(
        "p",
        (running ? "Worker running" : "Worker stopped") +
          " · Submissions " +
          (open ? "enabled" : "blocked") +
          " · " +
          starts +
          " of " +
          startLimit +
          " starts used",
      ),
    );
    if (reviewer)
      article.append(actions(release, overview.releases, runs, send));
  }
  if (runs.length) {
    const timings = disclosure("Run timing · " + runs.length);
    for (const run of runs) {
      const duration =
        run.elapsedMs == null
          ? "Partial history"
          : run.elapsedMs + " ms to last event";
      const timeline = disclosure(
        run.runId + " · " + run.state.replaceAll("_", " ") + " · " + duration,
      );
      const list = node("ol");
      for (const event of run.events)
        list.append(
          node(
            "li",
            event.event.replaceAll("_", " ") +
              " · " +
              (event.elapsedMs == null
                ? event.recorded
                : "+" + event.elapsedMs + " ms"),
          ),
        );
      timeline.append(list);
      timings.append(timeline);
    }
    article.append(timings);
  }
  return article;
}

export function mountOperations(host, role, api, page) {
  host.id = "graph-operations";
  host.classList.add("panel");
  const head = node("div", "", "head");
  const intro = node("div");
  const totals = node("p");
  intro.append(
    node(
      "h2",
      {
        "Human Approvals": "Worker controls",
        Observe: "Graph performance",
        Evals: "Graph evaluations",
      }[page] || "Graph workers",
    ),
    totals,
  );
  const refresh = node("button", "Refresh workers");
  refresh.type = "button";
  head.append(intro, refresh);
  const info = node("p");
  info.tabIndex = -1;
  info.setAttribute("role", "status");
  const content = node("div", "", "delivery-list");
  host.append(head, info, content);
  async function update(command) {
    if (!host.isConnected || refresh.disabled) return;
    refresh.disabled = content.inert = true;
    info.textContent = command
      ? "Applying worker change…"
      : "Checking workers…";
    try {
      const overview = await api(
        "graph-lifecycle",
        command ?? { op: "overview" },
      );
      if (!host.isConnected) return;
      if (overview.error) {
        info.textContent = overview.error;
        return;
      }
      const m = overview.metrics;
      const duration =
        m.meanCompletedMs == null
          ? ""
          : " · " +
            m.meanCompletedMs +
            " ms average across " +
            m.measured +
            " completed";
      totals.textContent =
        m.running +
        " of " +
        m.workers +
        " workers running · " +
        m.runs +
        " runs · " +
        m.awaitingApproval +
        " awaiting approval · " +
        m.reconciliation +
        " to reconcile · " +
        m.failed +
        " failed" +
        duration;
      content.replaceChildren(
        ...overview.releases.map((r) =>
          page === "Evals"
            ? evaluation(r)
            : worker(r, overview, role === "reviewer" && page === "Human Approvals", update),
        ),
      );
      info.textContent = command
        ? "Worker controls updated."
        : overview.releases.length
          ? ""
          : "Request review of a saved graph to see worker activity.";
    } catch {
      content.replaceChildren();
      totals.textContent = "";
      info.textContent = command
        ? "Outcome unconfirmed. Refresh workers before retrying."
        : "Could not load workers. Refresh workers to retry.";
    } finally {
      refresh.disabled = content.inert = false;
      if (command) info.focus();
    }
  }
  refresh.onclick = () => update();
  return update();
}
