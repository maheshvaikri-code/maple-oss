// Definitions and deployments belong to the attached lab, outside the shared draft.
const choices = {
  pattern: ["researcher", "planner", "critic"],
  model: ["concise", "detailed"],
  tool: ["lookup", "inventory", "none"],
  skill: ["summarize", "checklist"],
  knowledge: ["access", "returns", "none"],
  memory: ["session", "off"],
  guardrail: ["citations", "standard"],
};
const title = (word) => word[0].toUpperCase() + word.slice(1);
const cost = (micros) => "$" + (micros / 1e6).toFixed(6);
const current = (agent) => agent.versions.at(-1);
const replicas = (n) => Number(n) + (n === 1 ? " replica" : " replicas");
const view = (page, label, primary = false) =>
  `<button type="button" data-fleet-view="${page}" class="${primary ? "primary" : ""}">${label}</button>`;
const submit = (op, label, disabled = false, value = "", primary = false) =>
  `<button type="submit" data-fleet-action="${op}" value="${value}" class="${primary ? "primary" : ""}" ${disabled ? "disabled" : ""}>${label}</button>`;
const form = (content) => `<form class="mf-row">${content}</form>`;
const count = (label, n = 1, max = 4) =>
  `<label>${label}<input type="number" name="replicas" min="1" max="${max}" value="${n}" required></label>`;
const topic = (label) =>
  `<label class="mf-grow">${label}<input name="topic" value="access" required maxlength="128" autocomplete="off"></label>`;

export function mountFleet(root, scope, api, esc) {
  const author = scope.role === "author";
  if (!author && scope.role !== "reviewer") {
    root.hidden = true;
    return;
  }
  root.classList.add("panel");
  root.innerHTML = `<div class="head"><div><h2>Managed agents</h2>
    <p>Local lab · MAPLE simulated · Closing the lab clears all versions and deployments.</p></div>
    <div class="mf-row">${view("refresh", "Refresh agents")}<span class="mf-new"></span></div></div>
    <div role="status" tabindex="-1"></div><div class="mf-body"></div>`;
  const find = (selector) => root.querySelector(selector);
  const status = find('[role="status"]'),
    body = find(".mf-body");
  let snapshot,
    selected,
    page = "overview",
    query = "",
    stale = false,
    busy = false;
  const agent = () => snapshot.agents.find((item) => item.id === selected);

  function editor(item) {
    const clone = page === "clone";
    const config =
      page === "create"
        ? { name: "", prompt: "Review {topic}" }
        : current(item);
    const label = {
      create: "Create agent",
      save: "Save version",
      clone: "Create copy",
    }[page];
    return `<h3>${clone ? "Clone " + esc(config.name) : page === "create" ? "New agent" : "Edit definition · v" + item.versions.length}</h3>
      <form class="mf-editor">
      <label>Managed name<input name="name" required maxlength="64" pattern="[A-Za-z0-9][A-Za-z0-9_.\\-]{0,63}" autocomplete="off"
        value="${clone ? "" : esc(config.name)}" aria-describedby="mf-name"></label>
      <small id="mf-name">Start with a letter or digit. Use up to 64 letters, digits, dots, underscores or hyphens.</small>
      ${
        clone
          ? "<p>Your copy starts at v1 with no deployments or run history.</p>"
          : `
      <div class="mf-fields">${Object.entries(choices)
        .map(
          ([key, options]) =>
            `<label>${key === "model" ? "Model profile" : title(key)}<select name="${key}">${options
              .map(
                (value) =>
                  `<option value="${value}" ${config[key] === value ? "selected" : ""}>${value === "inventory" ? "Inventory (local MCP)" : title(value)}</option>`,
              )
              .join("")}</select></label>`,
        )
        .join("")}</div>
      <label>Prompt template<textarea name="prompt" rows="3" required maxlength="256" aria-describedby="mf-template">${esc(config.prompt)}</textarea></label>
      <small id="mf-template">Include {topic} once. Limit 256 UTF-8 bytes. Use synthetic data only.</small>
      <p>Session memory keeps up to four previous topics per replica. Citations require supporting evidence.</p>`
      }
      <div class="mf-row">${submit(page, label, false, "", true)}${view("overview", "Cancel changes")}</div></form>`;
  }

  function definition(item, version, compare = false) {
    const config = item.versions[version - 1],
      latest = current(item);
    return `<dl class="mf-fields">${["name", ...Object.keys(choices), "prompt"]
      .map((key) => {
        const changed = compare && latest[key] !== config[key];
        return `<div class="${key === "prompt" ? "mf-full" : ""}"><dt>${title(key)}${changed ? " · changed" : ""}</dt>
        <dd>${esc(config[key])}${changed ? `<strong>Now · ${esc(latest[key])}</strong>` : ""}</dd></div>`;
      })
      .join("")}</dl>`;
  }

  function history(item, canEdit) {
    const n = item.versions.length;
    return `<h3>Version history</h3><p>Compare a saved definition with v${n}. Restoring adds a new version and leaves deployments in place.</p>
      ${form(`<label>Compare version<select name="version">${item.versions
        .slice(0, -1)
        .map((_, i) => `<option value="${i + 1}">v${i + 1}</option>`)
        .reverse()
        .join("")}</select></label>
      ${canEdit ? submit("restore", "Restore version") : ""}`)}
      <div class="mf-compare">${definition(item, n - 1, true)}</div>`;
  }

  function evidence(run) {
    if (!run) return "<p>No result yet.</p>";
    return `<div class="mf-result"><strong class="${run.passed ? "mf-ok" : "mf-error"}">${run.passed ? "Passed" : "Failed"} · v${esc(run.version)}</strong>
      <p>${esc(run.reason)} · ${esc(run.tokens)} tokens · ${esc(run.elapsedMs)} ms · ${cost(run.costMicros)} estimated</p>
      ${author ? `<div class="mf-text">${esc(run.output)}</div>${run.trace.length ? `<details><summary>Execution trace</summary><div class="mf-text">${esc(run.trace.join("\n"))}</div></details>` : ""}` : "<small>Only the author can see output and traces.</small>"}</div>`;
  }

  function slot(item, key, locked, noWork) {
    const data = item[key],
      label = title(key),
      enabled = author && !item.archived;
    const approved = item.review?.state === "approved",
      pending = item.review?.state === "pending";
    const n = item.versions.length,
      passed = item.test?.version === n && item.test.passed;
    const disabled = !snapshot.limits.staging;
    let next = "";
    if (key === "staging" && enabled && !locked) {
      next = passed
        ? form(
            count("Stage replicas", data?.replicas) +
              submit(
                "stage",
                "Stage v" + n,
                disabled || noWork,
                "",
                data?.version !== n,
              ),
          )
        : "<p>Pass a test on v" + n + " to stage it.</p>";
    }
    if (key === "release") {
      const request = item.review;
      if (request)
        next = `<p class="${pending ? "mf-warn" : ""}">Review ${esc(request.state)} · v${esc(request.version)} · ${replicas(request.replicas)}</p>`;
      if (pending && !author)
        next += form(
          submit("decide", "Approve release", false, "approve", true) +
            submit("decide", "Reject release", false, "reject"),
        );
      if (enabled && locked)
        next += form(
          (approved
            ? submit(
                "promote",
                "Promote v" + request.version,
                disabled || noWork,
                "",
                true,
              )
            : "") + submit("cancel", "Cancel request"),
        );
      if (enabled && !locked)
        next +=
          passed && item.staging?.running && item.staging.version === n
            ? form(
                count("Release replicas") +
                  submit("submit", "Request release", disabled, "", true),
              )
            : "<p>Stage a passing version before requesting review.</p>";
    }
    const frozen = key === "staging" && locked;
    const controls =
      data && enabled
        ? `
      ${frozen ? "<small>Stopping or rolling back cancels the review.</small>" : ""}
      ${form(
        (frozen
          ? submit("operate", "Stop", false, "stop")
          : data.running
            ? submit("operate", "Stop", false, "stop") +
              submit("operate", "Restart", disabled, "restart")
            : submit("operate", "Start", disabled, "start")) +
          submit("operate", "Roll back", false, "rollback"),
      )}
      ${frozen ? "" : form(count(label + " replicas", data.replicas, key === "release" ? data.capacity : 4) + submit("operate", "Scale", disabled, "scale"))}
      ${data.running ? form(topic(label + " topic") + submit("invoke", "Run " + key, disabled || noWork)) : ""}
      <small>Rollback ${data.previous ? `restores v${esc(data.previous.version)} · ${replicas(data.previous.replicas)}` : "clears this deployment"}.</small>`
        : "";
    return `<div data-environment="${key}"><h4>${label}</h4>
      ${
        data
          ? `<strong class="${data.running ? "mf-ok" : "mf-warn"}">${data.running ? "Running" : "Stopped"} · v${esc(data.version)} · ${replicas(data.replicas)}</strong>
      <small>Generation ${esc(data.generation)} · Capacity ${esc(data.capacity)}</small>`
          : "<p>Not deployed</p>"
      }
      ${next}${controls}</div>`;
  }

  function overview(item, locked, canEdit) {
    const m = item.metrics,
      n = item.versions.length,
      limits = snapshot.limits;
    const noWork = limits.paused || limits.used >= limits.limit;
    const canArchive =
      !locked && !item.staging?.running && !item.release?.running;
    return `<div class="mf-row">${canEdit ? view("save", "Edit definition") : ""}
      ${author && !item.archived && snapshot.agents.length < 16 ? view("clone", "Clone agent") : ""}
      ${author ? form(item.archived ? submit("unarchive", "Unarchive agent") : submit("archive", "Archive agent", !canArchive)) : ""}</div>
      ${author && !canArchive ? "<small>Stop both deployments and resolve any review before archiving.</small>" : ""}
      ${n >= 32 ? "<small>Version limit reached. Clone this definition to continue editing.</small>" : ""}
      <details ${author ? "" : "open"}><summary>Definition · v${n} · ${esc(current(item).pattern)} · ${esc(current(item).model)}</summary>${definition(item, n)}</details>
      <div class="mf-block"><h4>Test evidence</h4>
      ${author && !item.archived && !locked ? form(topic("Evaluation topic") + submit("test", "Test v" + n, noWork, "", !item.test?.passed)) : ""}
      ${evidence(item.test)}</div>
      <div class="mf-slots">${slot(item, "staging", locked, noWork)}${slot(item, "release", locked, noWork)}</div>
      ${item.last ? `<div class="mf-block"><h4>Latest invocation · ${esc(item.last.environment)} · Instance ${esc(item.last.instance)}</h4>${evidence(item.last)}</div>` : ""}
      <div class="mf-block"><h4>Simulated usage</h4><dl class="mf-fields">
      ${Object.entries({
        Runs: m.runs,
        Failures: m.failures,
        "Pass rate": m.runs
          ? ((100 * (m.runs - m.failures)) / m.runs).toFixed(1) + "%"
          : "No runs",
        "Mean latency": m.runs
          ? (m.totalMs / m.runs).toFixed(1) + " ms"
          : "No runs",
        "Total time": m.totalMs + " ms",
        Tokens: m.tokens,
        "Estimated cost": cost(m.costMicros),
      })
        .map(
          ([key, value]) => `<div><dt>${key}</dt><dd>${esc(value)}</dd></div>`,
        )
        .join("")}</dl>
      <small>Tests and invocations across all versions. USD 0.000001 per synthetic token. No charges.</small></div>
      <details><summary>Recent agent activity</summary>${
        snapshot.audit
          .filter((row) => row.id === item.id)
          .map(
            (row) =>
              `<p>r${esc(row.revision)} · ${esc(row.role)} · ${esc(row.op === "decide" ? (row.approve ? "approved" : "rejected") : row.op)} ${esc(row.action || "")} ${esc(row.environment || "")} ${row.replicas ? replicas(row.replicas) : ""}</p>`,
          )
          .join("") || "<p>No entries in the last 32 changes.</p>"
      }</details>`;
  }

  function catalog() {
    const rows = snapshot.agents.filter((item) =>
      current(item).name.toLowerCase().includes(query.trim().toLowerCase()),
    );
    find(".mf-list").innerHTML =
      rows
        .map(
          (item) =>
            `<button type="button" data-agent-id="${esc(item.id)}" aria-pressed="${item.id === selected}">
        ${esc(current(item).name)}<small>v${item.versions.length} · ${item.archived ? "Archived" : item.review?.state === "pending" ? "Review pending" : item.release ? "Release v" + esc(item.release.version) + (item.release.running ? " running" : " stopped") : item.staging ? "Staging v" + esc(item.staging.version) : "Draft"}</small></button>`,
        )
        .join("") || "<p>No matching agents.</p>";
  }

  function detail() {
    const item = agent();
    if (["create", "save", "clone"].includes(page)) return editor(item);
    if (!item)
      return `<h3>No managed agents yet</h3><p>${author ? "Choose New agent to configure and test your first definition." : "An author can create an agent and request a release here."}</p>`;
    const locked = ["approved", "pending"].includes(item.review?.state);
    const n = item.versions.length,
      canEdit = author && !item.archived && !locked && n < 32;
    return `<div class="mf-row"><h3 class="mf-grow">${esc(current(item).name)} · v${n}${item.archived ? " · Archived" : ""}</h3>
      ${n < 2 ? "" : page === "history" ? view("overview", "Overview") : view("history", "Version history")}</div>
      ${page === "history" ? history(item, canEdit) : overview(item, locked, canEdit)}`;
  }

  function render() {
    delete root.dataset.dirty;
    const { limits, revision, agents } = snapshot;
    limits.used = Math.max(
      limits.used,
      Number(root.parentElement.dataset.used || 0),
    );
    find(".mf-new").innerHTML =
      author && agents.length < 16
        ? view("create", "New agent", !agents.length)
        : "";
    body.innerHTML = `<div class="mf-meta">Revision ${esc(revision)} · ${agents.length}/16 agents · <span data-agent-usage>${esc(limits.used)}</span>/${esc(limits.limit)} shared work units used
      ${limits.paused ? " · Work paused" : limits.used >= limits.limit ? " · Budget exhausted" : ""}${limits.staging ? "" : " · Deployments disabled"}</div>
      <div class="mf-layout">${agents.length ? `<div class="mf-catalog"><label>Find managed agents<input type="text" value="${esc(query)}" autocomplete="off"></label><div class="mf-list"></div></div>` : ""}
      <div class="mf-detail" tabindex="-1">${detail()}</div></div>`;
    if (agents.length) catalog();
  }

  async function load(command = {}) {
    if (busy) return;
    busy = true;
    root.toggleAttribute("data-submitting", Boolean(command.op));
    root.setAttribute("aria-busy", "true");
    body.inert = true;
    status.className = "";
    status.textContent = command.op
      ? "Applying agent change…"
      : "Loading managed agents…";
    try {
      const result = await api("agent-fleet", command);
      if (!root.isConnected) return;
      if (typeof result?.available !== "boolean")
        throw Error("Missing availability");
      if (
        !result.available ||
        ["tenant", "workspace", "role"].some(
          (key) => result[key] !== scope[key],
        )
      ) {
        root.hidden = true;
        root.replaceChildren();
        return;
      }
      if (
        !Array.isArray(result.agents) ||
        !Array.isArray(result.audit) ||
        !Number.isInteger(result.revision) ||
        !result.limits ||
        (command.op &&
          (result.revision !== command.revision + 1 ||
            result.audit[0]?.op !== command.op))
      )
        throw Error("Incomplete snapshot");
      stale = false;
      root.hidden = false;
      snapshot = result;
      if (command.op) {
        selected = result.audit[0].id;
        query = "";
      }
      selected = agent()?.id ?? snapshot.agents[0]?.id;
      page = "overview";
      render();
      const run =
        command.op === "test"
          ? agent().test
          : command.op === "invoke"
            ? agent().last
            : null;
      status.textContent = run
        ? run.passed
          ? "Run passed."
          : "Run failed. " + run.reason
        : command.op
          ? "Saved agent change · r" + result.revision
          : "";
      if (run && !run.passed) status.className = "mf-error";
    } catch (error) {
      status.className = "mf-error";
      stale = !error.message.includes("400") || !command.op;
      if (stale) {
        for (const button of root.querySelectorAll(
          "button:not([data-fleet-view=refresh])",
        ))
          button.disabled = true;
      }
      status.textContent = error.message.includes("409")
        ? "Change blocked. Check the agent state and refresh agents before trying again."
        : error.message.includes("400")
          ? "Check the name, template and input limits, then retry."
          : "Could not confirm the current state. Refresh agents to retry.";
    } finally {
      body.inert = false;
      busy = false;
      root.removeAttribute("data-submitting");
      root.removeAttribute("aria-busy");
      if (status.className || command.op) status.focus();
    }
  }

  root.onclick = (event) => {
    const button = event.target.closest("button");
    if (!button || button.disabled || busy) return;
    const { fleetView, agentId } = button.dataset;
    if (!fleetView && !agentId) return;
    if (stale && fleetView !== "refresh") return;
    if (
      root.hasAttribute("data-dirty") &&
      !confirm("Discard unsaved definition changes?")
    )
      return;
    if (fleetView === "refresh") return void load();
    if (agentId) selected = agentId;
    page = fleetView || "overview";
    status.textContent = "";
    render();
    (find(".mf-editor input") || find(".mf-detail")).focus();
  };
  root.oninput = ({ target }) => {
    target.setCustomValidity?.("");
    if (target.closest(".mf-editor")) root.dataset.dirty = "";
    if (!stale && target.closest(".mf-catalog")) {
      query = target.value;
      catalog();
    }
    if (target.name === "version")
      find(".mf-compare").innerHTML = definition(
        agent(),
        Number(target.value),
        true,
      );
  };
  root.onsubmit = (event) => {
    event.preventDefault();
    const { target, submitter } = event;
    if (!submitter || submitter.disabled || busy || stale) return;
    const op = submitter.dataset.fleetAction;
    const fields = Object.fromEntries(new FormData(target));
    if (
      fields.name &&
      snapshot.agents.some(
        (item) =>
          (op !== "save" || item.id !== selected) &&
          current(item).name.toLowerCase() === fields.name.toLowerCase(),
      )
    )
      target.elements
        .namedItem("name")
        .setCustomValidity("Choose a unique managed name.");
    if (
      fields.prompt &&
      (!/^[^{}]*\{topic\}[^{}]*$/.test(fields.prompt) ||
        new TextEncoder().encode(fields.prompt).length > 256)
    )
      target.elements.prompt.setCustomValidity(
        "Use one {topic} placeholder and up to 256 UTF-8 bytes.",
      );
    if (
      fields.topic &&
      (!fields.topic.trim() ||
        new TextEncoder().encode(fields.topic).length > 128)
    )
      target.elements.topic.setCustomValidity(
        "Enter a topic up to 128 UTF-8 bytes.",
      );
    if (!target.reportValidity()) return;
    if (fields.replicas) fields.replicas = Number(fields.replicas);
    if (fields.version) fields.version = Number(fields.version);
    if (op === "decide") fields.approve = submitter.value === "approve";
    if (op === "operate" || op === "invoke")
      fields.environment =
        target.closest("[data-environment]").dataset.environment;
    if (op === "operate") {
      fields.action = submitter.value;
      if (fields.action === "rollback") {
        const prior = agent()[fields.environment].previous;
        const effect = prior
          ? "Restore v" + prior.version + " with " + replicas(prior.replicas)
          : "Clear the deployment";
        if (
          !confirm(
            effect +
              " for " +
              current(agent()).name +
              " in " +
              fields.environment +
              "?",
          )
        )
          return;
      }
    }
    void load({
      op,
      revision: snapshot.revision,
      id: op === "create" ? "" : selected,
      fields,
    });
  };
  return load();
}
