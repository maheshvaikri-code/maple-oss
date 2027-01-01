import { stateChip } from "./states.js";

const sheet = document.createElement("link");
sheet.rel = "stylesheet";
sheet.href = "/graph-lifecycle.css";
document.head.append(sheet);

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function button(label, action, style) {
  const el = node("button", label, style);
  el.type = "button";
  el.onclick = action;
  return el;
}

function decision(article, command, send) {
  const label = node("label", "Graph approval key");
  const key = node("input");
  key.type = "password";
  key.autocomplete = "off";
  key.required = true;
  label.append(key);
  const actions = node("div", "", "actions");
  function record(approve) {
    if (!key.reportValidity()) return;
    const body = { ...command, key: key.value };
    if (command.op === "decide") body.approve = approve;
    key.value = "";
    send(body);
  }
  actions.append(label);
  if (command.op === "decide")
    actions.append(button("Reject release", () => record(false)));
  actions.append(
    button(
      command.op === "decide" ? "Approve release" : "Approve run",
      () => record(true),
      "primary",
    ),
  );
  article.append(actions);
}

function approvals(content, overview, reviewer, api, send) {
  const pending = overview.runs.filter(
    (run) => run.state === "awaiting_approval",
  );
  if (!pending.length && !overview.releases.length)
    content.append(node("p", "No graph requests in this project."));
  for (const {
    runId,
    capability,
    generation,
    next,
    decision: token,
  } of pending) {
    const article = node("article");
    article.append(
      node("h3", capability + " · Run approval"),
      node("code", runId),
      node("p", "Generation " + generation + " · Next " + next),
    );
    if (reviewer && token)
      decision(article, { op: "approve", runId, decision: token }, send);
    content.append(article);
  }
  for (const release of overview.releases) {
    const { version, fingerprint, simulation, capability, state } = release;
    const article = node("article");
    const title = node("div", "", "actions");
    title.append(node("h3", capability), stateChip(state));
    article.append(
      title,
      node("p", "Saved v" + version + " · Simulation " + simulation),
      node("code", "Fingerprint " + fingerprint),
    );
    if (release.recovering)
      article.append(
        node(
          "p",
          "Approval restarts this worker and resumes eligible saved runs. Pending steps still need separate approval.",
        ),
      );
    const definition = node("details");
    const summary = node("summary", "Saved definition");
    const preview = node("pre", "Loading definition…");
    preview.tabIndex = 0;
    definition.append(summary, preview);
    article.append(definition);
    content.append(article);
    // Only expose the decision after its immutable saved graph is available.
    Promise.all([
      api("graph-designer", { op: "get", version }),
      api("graph-designer", { op: "run", id: simulation }),
    ])
      .then(([result, report]) => {
        if (!article.isConnected) return;
        if (
          result.version !== version ||
          !result.document ||
          report.version !== version ||
          report.id !== simulation ||
          !["completed", "interrupted"].includes(report.status)
        )
          throw Error();
        const steps = report.checkpoints
          ?.map((step) => step.next || "End")
          .filter((name, index, all) => name !== all[index - 1])
          .map((name) => name.replaceAll("_", " "));
        const trace = steps?.length
          ? "Checkpoint history · " + steps.join(" → ")
          : "Committed edges · " + (report.covered.join(", ") || "None");
        definition.before(
          node(
            "p",
            report.status +
              " · " +
              trace +
              (report.checkpointsTruncated ? " · Partial history" : ""),
          ),
        );
        preview.textContent = JSON.stringify(result.document, null, 2);
        if (reviewer && state === "pending")
          decision(article, { op: "decide", version, fingerprint }, send);
      })
      .catch(() => {
        summary.textContent = "Review evidence unavailable. Refresh to retry.";
        preview.remove();
      });
  }
}

function deployment(content, overview, history, selected, choose, send) {
  const label = node("label", "Saved version");
  const picker = node("select");
  for (const { id, name } of history.versions)
    picker.add(new Option(name + " · v" + id, String(id)));
  picker.disabled = !picker.length;
  if (history.versions.some((row) => row.id === selected))
    picker.value = String(selected);
  label.append(picker);
  const actions = node("div", "", "actions");
  const status = node("div", "", "actions");
  status.setAttribute("role", "status");
  actions.append(label, status);
  content.append(actions);
  picker.onchange = () => {
    const version = Number(picker.value);
    choose(version);
    const release = overview.releases.find((row) => row.version === version);
    const evidence = history.runs.find(
      (run) =>
        run.version === version &&
        ["interrupted", "completed"].includes(run.status),
    );
    status.replaceChildren();
    if (release) {
      status.append(stateChip(release.state), node("span", release.capability));
      if (release.state === "rejected")
        status.append("Save and simulate a new version to request review.");
    } else if (!evidence) {
      status.append(
        version
          ? "Simulate this saved version before requesting review."
          : "Save a version and simulate it first.",
      );
    } else {
      status.append(
        node("span", "Simulation " + evidence.id + " · " + evidence.status),
      );
      if (overview.canSubmit)
        status.append(
          button(
            "Request review",
            () => send({ op: "propose", version }),
            "primary",
          ),
        );
    }
    const onward = button(
      release?.state === "approved" ? "Workflow Runs" : "Human Approvals",
    );
    onward.dataset.action = "page:" + onward.textContent;
    if (release?.state === "approved")
      onward.dataset.deployment = release.capability;
    status.append(onward);
  };
  picker.onchange();
}

export function mountDelivery(host, role, api, page, capability) {
  const designer = page === "Graph Designer";
  const execution = page === "Workflow Runs";
  const reviewer = role === "reviewer";
  const panel = node("section", "", "panel");
  panel.id = "graph-delivery";
  const head = node("div", "", "head");
  const intro = node("div");
  const title = designer
    ? "Deploy"
    : execution
      ? "Graph runs"
      : "Graph approvals";
  const guidance = designer
    ? "Request independent review of a saved version. Unsaved edits stay in the designer."
    : execution
      ? "Approved versions run with synthetic data and offline handlers."
      : reviewer
        ? "Check the saved graph and use the separate graph approval key for each decision."
        : "A separate reviewer must approve graph releases and paused runs.";
  intro.append(node("h2", title), node("p", "Local lab · " + guidance));
  const refresh = button("Refresh", () => update());
  head.append(intro, refresh);
  const info = node("p");
  info.setAttribute("role", "status");
  info.tabIndex = -1;
  const content = node("div", "", "delivery-list");
  panel.append(head, info, content);
  host.append(panel);
  const request = (body) => api("graph-lifecycle", body);
  let runtime,
    selected,
    revision = 0,
    deferred = false;
  let extendCatalog;

  function openReceipt(initial = { capability }) {
    if (runtime?.hasAttribute("aria-busy")) {
      info.textContent = "Wait for the submission receipt.";
      return;
    }
    const target = node("section", "Loading registered graphs…", "panel");
    target.id = "graph-runtime";
    runtime?.remove();
    runtime = target;
    extendCatalog = null;
    panel.before(target);
    import("./graph-runtime.js")
      .then(({ mountRuntime }) => {
        if (target.isConnected)
          return mountRuntime(target, request, {
            ...initial,
            onStatus: () => update(),
            onCatalogReady: (extend) => {
              if (target.isConnected) extendCatalog = extend;
            },
          });
      })
      .catch(() => {
        target.textContent =
          "Registered execution unavailable. Refresh Studio to retry.";
      });
  }

  function recent(runs) {
    if (!runs.length)
      content.append(node("p", "No graph runs in this project."));
    for (const { capability, runId, state } of runs) {
      const row = node("article", "", "actions");
      const name = node("div");
      name.append(node("h3", capability), node("code", runId));
      row.append(
        name,
        stateChip(state),
        button("Open receipt", () => openReceipt({ capability, runId })),
      );
      content.append(row);
    }
  }

  async function update(body = { op: "overview" }) {
    if (!host.isConnected) return;
    if (panel.hasAttribute("data-writing")) {
      deferred = true;
      return;
    }
    const id = ++revision;
    const writing = body.op !== "overview";
    panel.toggleAttribute("data-writing", writing);
    refresh.disabled = true;
    content.inert = true;
    info.textContent = writing ? "Recording request…" : "Checking project…";
    try {
      const [overview, history] = await Promise.all([
        request(body),
        designer && api("graph-designer", { op: "list" }),
      ]);
      if (!host.isConnected || id !== revision) return;
      if (overview.error) {
        info.textContent = overview.error;
        return;
      }
      if (!Array.isArray(overview.releases) || !Array.isArray(overview.runs))
        throw Error();
      content.replaceChildren();
      if (designer)
        deployment(
          content,
          overview,
          history,
          selected,
          (version) => (selected = version),
          update,
        );
      else if (execution) {
        recent(overview.runs);
        const approved = overview.releases.filter(
          (row) => row.state === "approved",
        );
        const known = new Set(
          Array.from(
            runtime?.querySelector("select")?.options ?? [],
            (option) => option.value,
          ),
        );
        if (!runtime || (!known.size && approved.length)) openReceipt();
        else if (
          extendCatalog &&
          approved.some((row) => !known.has(row.capability))
        ) {
          const catalog = await request({ op: "catalog" });
          if (!host.isConnected || id !== revision) return;
          extendCatalog?.(catalog);
        }
      } else approvals(content, overview, reviewer, api, update);
      info.textContent = writing
        ? body.op === "propose"
          ? "Review requested."
          : "Decision recorded."
        : "";
    } catch {
      if (id !== revision) return;
      content.replaceChildren();
      info.textContent = writing
        ? "Outcome unconfirmed. Refresh before trying again."
        : "Could not load graph activity. Refresh to retry.";
    } finally {
      if (id === revision) {
        panel.removeAttribute("data-writing");
        refresh.disabled = content.inert = false;
        if (writing) info.focus();
        if (deferred) {
          deferred = false;
          update();
        }
      }
    }
  }
  if (designer)
    host.parentElement.addEventListener("graph-saved", (event) => {
      selected = event.detail;
      update();
    });
  update();
}
