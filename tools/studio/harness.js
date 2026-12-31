// Local lab only. A run advances exclusively through explicit, fenced commands.
const numbers = [
  ["maxCost", "Budget (USD)", 1200, 100000],
  ["maxDays", "Delivery (days)", 10, 30],
  ["workers", "Workers", 3, 3],
  ["maxSteps", "Turn limit", 12, 20],
  ["tokenLimit", "Token limit", 4096, 100000],
  ["contextBytes", "Context (bytes)", 512, 4096, 128],
];
const examples = [
  "Find the cheapest supplier within 5 days.",
  "Choose the fastest delivery. Exclude Atlas.",
  "Compare all three suppliers with a budget of $900.",
];
const suppliers = { Atlas: [1050, 5], Beacon: [850, 9], Cedar: [1150, 3] };
const editor = `
<form id="h-editor" novalidate>
  <label>Saved version<select id="h-version"></select></label>
  <details id="h-config">
    <summary>Configuration</summary>
    <label>Name<input name="name" required maxlength="40" pattern="[A-Za-z][A-Za-z0-9_\\-]{0,39}" value="Procurement" title="Start with a letter. Use letters, numbers, underscores or hyphens."></label>
    <label>Strategy<select name="strategy">
      <option value="balanced">Balanced</option>
      <option value="lowest_cost">Lowest cost</option>
      <option value="fastest">Fastest delivery</option>
    </select></label>
    <label>Evidence<select name="dataset">
      <option value="missing_quote">Missing Beacon quote</option>
      <option value="standard">All quotes available</option>
      <option value="custom">Enter synthetic quotes</option>
    </select></label>
    <fieldset id="h-quotes" hidden disabled><legend>Supplier quotes</legend>
      ${Object.entries(suppliers)
        .map(
          ([name, [price, days]]) => `<div class="h-fields">
        <label>${name} USD<input id="h-price-${name}" type="number" min="1" max="100000" value="${price}" required></label>
        <label>${name} days<input id="h-days-${name}" type="number" min="1" max="30" value="${days}" required></label>
      </div>`,
        )
        .join("")}
    </fieldset>
    <div class="h-fields">${numbers
      .map(
        ([key, label, value, max, min = 1]) =>
          `<label>${label}<input name="${key}" type="number" required min="${min}" max="${max}" value="${value}"></label>`,
      )
      .join("")}</div>
    <label class="h-tools"><input type="checkbox" name="tools" checked>Allow local tools</label>
    <label class="h-tools"><input type="checkbox" name="reviewTools">Review archive lookup</label>
    <small>Beacon’s missing quote requires a tool lookup. Final release always needs review.</small>
  </details>
  <button id="h-save" type="button">Save version</button>
  <label>Goal<textarea id="h-goal" maxlength="512" rows="3" aria-describedby="h-help">Compare Atlas, Beacon and Cedar. Recommend a supplier within 10 days.</textarea></label>
  <small id="h-help">Try “exclude Atlas”, “budget $900”, “fastest” or “cheapest”. Use synthetic data only.</small>
  <button type="button" id="h-submit">Queue run</button>
  <button type="button" id="h-branch">Branch with this goal</button>
  <small id="h-parent"></small>
</form>`;

const keyOf = (config) => config.name + ":" + config.version;
const labelOf = (config) => config.name + " v" + config.version;
const short = (id) => id.slice(0, 8);

function options(select, entries, selected, empty) {
  if (!entries.length) entries = [["", empty]];
  if (
    select.length !== entries.length ||
    entries.some(
      ([value, label], i) =>
        select.options[i].value !== value || select.options[i].text !== label,
    )
  )
    select.replaceChildren(
      ...entries.map(([value, label]) => new Option(label, value)),
    );
  select.value = selected;
}

// Preserve focus, file disclosures and scroll position across identical snapshots.
function update(node, html) {
  if (node.innerHTML !== html) node.innerHTML = html;
}

export function mountHarness(root, scope, api, esc) {
  const author = scope.role === "author";
  const get = (name) => root.querySelector("#h-" + name);
  root.classList.add("panel");
  root.innerHTML = `
    <div class="h-bar">
      <div><h2>Agent supervisor · Procurement</h2><p id="h-meter">Reading local journal…</p></div>
      <button id="h-refresh">Refresh runs</button>
    </div>
    <p id="h-error" role="alert" tabindex="-1"></p>
    <p id="h-notice" role="status"></p>
    <div id="h-body" hidden>
      ${author ? editor : ""}
      <section id="h-record" aria-label="Run journal">
        <div class="h-bar"><label>Run history<select id="h-history"></select></label>
          <strong id="h-status" role="status" tabindex="-1"></strong></div>
        <div id="h-empty"><h3>No runs yet</h3>
          <p>${author ? "Save a version and queue a goal. Run one turn at a time or continue until review." : "An author must queue a run before you can inspect the plan."}</p>
          <p>Each turn uses one shared work unit. The reviewer checks the recommendation and its sources before release.</p>
          ${
            author
              ? `<h3>Try a goal</h3><p>Choose an example to replace the draft goal.</p>
            ${examples.map((text, i) => `<button type="button" data-example="${i}">${text}</button>`).join("")}`
              : ""
          }
        </div>
        <div id="h-active" hidden>
          <h3 id="h-title"></h3><p id="h-info"></p>
          <p id="h-usage" aria-live="polite"></p>
          <div class="h-controls">
            ${
              author
                ? `<button id="h-run" class="primary">Run continuously</button>
              <button id="h-step">Step</button><button id="h-pause">Pause</button>
              <button id="h-resume" class="primary">Resume</button>
              <button id="h-cancel" class="danger">Cancel run</button>`
                : ""
            }
          </div>
          <p id="h-summary"></p>
          ${author ? "" : `<div class="h-controls"><button id="h-allow" class="primary">Allow one lookup</button><button id="h-refuse" class="danger">Deny lookup</button></div>`}
          <div class="h-trace">
            <div><h3>Plan</h3><ol id="h-plan"></ol></div>
            <div><h3>Events</h3><ol id="h-events" aria-label="Events by turn" tabindex="0"></ol></div>
          </div>
          <h3>Checks and files</h3><ul id="h-checks"></ul><div id="h-files"></div>
          ${scope.role === "reviewer" ? `<div class="h-controls"><button id="h-approve" class="primary">Approve release</button><button id="h-deny" class="danger">Deny release</button></div>` : ""}
        </div>
      </section>
    </div>`;
  const form = get("editor"),
    history = get("history"),
    version = get("version");
  const mounted = () => root.isConnected && get("history") === history;
  let snapshot,
    run,
    busy = false,
    continuous = false,
    stale = false;
  let timer,
    sequence = 0,
    dirty = false;

  function syncQuotes() {
    get("quotes").hidden = get("quotes").disabled =
      form.elements.namedItem("dataset").value !== "custom";
  }

  function loadConfig(config) {
    for (const key of [
      "name",
      "strategy",
      "dataset",
      ...numbers.map(([k]) => k),
    ])
      form.elements.namedItem(key).value = config[key];
    for (const [name, [price, days]] of Object.entries(
      config.quotes || suppliers,
    )) {
      get("price-" + name).value = price;
      get("days-" + name).value = days;
    }
    syncQuotes();
    form.elements.namedItem("tools").checked = config.tools;
    form.elements.namedItem("reviewTools").checked = Boolean(
      config.reviewTools,
    );
    dirty = false;
  }

  function controls() {
    const status = run?.status;
    const queued = status === "queued";
    const locked = busy || continuous;
    history.disabled = locked || !run;
    get("refresh").disabled = locked;
    const toggle = (name, show, disabled = false) => {
      const button = get(name);
      if (!button) return;
      button.hidden = !show;
      button.disabled = stale || busy || disabled;
    };
    const limits = snapshot?.limits;
    const exhausted = limits?.paused || limits?.used >= limits?.limit;
    if (author) {
      version.disabled = locked || !version.value;
      toggle("save", true, continuous);
      toggle("submit", true, continuous || !version.value || dirty);
      toggle("branch", status === "completed", continuous);
      get("parent").textContent =
        status === "completed"
          ? "Branches use " + labelOf(run.config) + " and require new review."
          : "";
      get("save").classList.toggle("primary", !version.value || dirty);
      get("save").textContent = dirty
        ? "Save changes as new version"
        : "Save version";
      get("submit").classList.toggle(
        "primary",
        !!version.value && !dirty && !queued && status !== "paused",
      );
      toggle("run", queued && !continuous, exhausted);
      toggle("step", queued && !continuous, exhausted);
      toggle("pause", queued);
      toggle("resume", status === "paused");
      toggle(
        "cancel",
        queued || ["paused", "review", "permission"].includes(status),
      );
    }
    toggle("allow", status === "permission");
    toggle("refuse", status === "permission");
    toggle(
      "approve",
      status === "review" && Object.keys(run.work.files).length > 0,
    );
    toggle(
      "deny",
      status === "review" && Object.keys(run.work.files).length > 0,
    );
  }

  function renderRun() {
    get("empty").hidden = !!run;
    get("active").hidden = !run;
    if (get("status").textContent !== (run?.status || ""))
      get("status").textContent = run?.status || "";
    get("status").dataset.state = run?.status || "";
    if (!run) return;
    const { config, goal, parent, spent, turns, events, work, status } = run;
    get("title").textContent = goal;
    get("info").textContent = [
      labelOf(config),
      config.strategy.replaceAll("_", " "),
      "$" + config.maxCost,
      config.maxDays + " days",
      config.workers + " workers",
      parent && "From " + short(parent),
    ]
      .filter(Boolean)
      .join(" · ");
    get("usage").textContent =
      `${turns} / ${config.maxSteps} turns · ${spent} / ${config.tokenLimit} tokens · $${(spent / 1e6).toFixed(6)} simulated`;
    get("summary").textContent = work.summary || "";
    update(
      get("plan"),
      work.plan
        .map(
          (p) =>
            `<li><span>${esc(p.name)}</span><b data-state="${esc(p.status)}">${esc(p.status)}</b></li>`,
        )
        .join("") || "<li>Waiting for the first turn.</li>",
    );
    const log = get("events");
    const atEnd = log.scrollHeight - log.scrollTop <= log.clientHeight + 8;
    update(
      log,
      events
        .map(
          (e) =>
            `<li><b>Turn ${esc(e.turn)} · ${esc(e.kind)}</b> ${esc(e.message)}</li>`,
        )
        .join("") || "<li>No events recorded.</li>",
    );
    if (atEnd) log.scrollTop = log.scrollHeight;
    update(
      get("checks"),
      work.checks
        .map(
          (c) =>
            `<li><span>${esc(c.name)}</span><b data-state="${c.passed ? "done" : "failed"}">${c.passed ? "Passed" : "Failed"}</b></li>`,
        )
        .join(""),
    );
    const files = get("files");
    const fileKey = run.id + status;
    if (files.dataset.key !== fileKey) {
      files.dataset.key = fileKey;
      files.innerHTML =
        Object.entries(work.files)
          .map(
            ([name, text]) =>
              `<details${name === "recommendation.md" ? " open" : ""}><summary>${esc(name)}</summary><pre>${esc(text)}</pre></details>`,
          )
          .join("") ||
        (["cancelled", "denied", "failed", "held"].includes(status)
          ? "<p>No files released.</p>"
          : "<p>Files remain private until independent approval.</p>");
    }
  }

  function render(data, op) {
    const initial = !snapshot;
    snapshot = data;
    const { definitions, runs, limits } = data;
    get("body").hidden = false;
    get("meter").textContent =
      `Synthetic data · ${limits.used} / ${limits.limit} shared units used` +
      (data.observationGaps
        ? " · Missing Observe records: " + data.observationGaps
        : "") +
      (limits.paused
        ? " · Lab paused"
        : limits.used >= limits.limit
          ? " · Budget exhausted"
          : "");
    if (author) {
      const firstVersion = !version.value && !dirty;
      const selected =
        op === "save"
          ? definitions.at(-1)
          : definitions.find((d) => keyOf(d) === version.value) ||
            definitions.at(-1);
      options(
        version,
        definitions.map((d) => [keyOf(d), labelOf(d)]),
        selected ? keyOf(selected) : "",
        "No saved version",
      );
      if (selected && (firstVersion || op === "save")) loadConfig(selected);
      if (initial || op === "save") get("config").open = !selected;
    }
    const id = op && op !== "save" ? data.selected : run?.id || data.selected;
    run = runs.find((r) => r.id === id) || runs[0];
    options(
      history,
      runs.map((r) => [
        r.id,
        `${short(r.id)} · ${labelOf(r.config)} · ${r.status}`,
      ]),
      run?.id || "",
      "No recorded runs",
    );
    renderRun();
  }

  function onVisibility() {
    if (document.hidden && continuous) {
      continuous = false;
      document.removeEventListener("visibilitychange", onVisibility);
      if (mounted() && !busy) {
        get("notice").textContent =
          "Continuous execution stopped when the tab was hidden.";
        controls();
        schedule();
      }
    }
  }

  function schedule() {
    clearTimeout(timer);
    if (stale || !snapshot) return;
    timer = setTimeout(
      () => {
        if (!mounted()) {
          document.removeEventListener("visibilitychange", onVisibility);
          return;
        }
        if (document.hidden && continuous) return onVisibility();
        if (continuous) request({ op: "step", id: run.id });
        else if (!document.hidden)
          request(run ? { op: "replay", id: run.id } : {}, true);
        else schedule();
      },
      continuous ? 900 : 2000,
    );
  }

  async function request(body = {}, quiet = false) {
    if (!mounted() || busy) return;
    if (
      body.op === "decide" &&
      (document.hidden ||
        run?.status !== "review" ||
        !Object.keys(run.work.files).length)
    )
      return;
    if (continuous && document.hidden) return onVisibility();
    clearTimeout(timer);
    const ticket = ++sequence;
    const write = body.op && body.op !== "replay";
    const focused = document.activeElement;
    busy = !quiet;
    if (busy) {
      get("error").textContent = "";
      get("notice").textContent = write
        ? "Recording command…"
        : "Reading journal…";
      controls();
    }
    try {
      if (body.op === "save") get("config").inert = true;
      if (write)
        Object.assign(body, {
          revision: snapshot.revision,
          key: crypto.randomUUID(),
        });
      const result = await api("agent-harness", body);
      if (!mounted() || ticket !== sequence) return;
      if (
        result.available !== true ||
        ["role", "workspace", "tenant"].some(
          (key) => result[key] !== scope[key],
        )
      ) {
        root.replaceChildren();
        document.removeEventListener("visibilitychange", onVisibility);
        root.hidden = true;
        run = snapshot = null;
        continuous = false;
        return;
      }
      stale = false;
      if (
        body.op === "replay" &&
        (result.selected !== body.id ||
          !result.runs.some((r) => r.id === body.id))
      )
        throw Error("missing");
      const changed = snapshot?.revision !== result.revision;
      if (
        !quiet ||
        changed ||
        ["used", "limit", "paused"].some(
          (key) => result.limits[key] !== snapshot.limits[key],
        ) ||
        result.runs.find((r) => r.id === run?.id)?.status !== run?.status
      )
        render(result, body.op);
      if (body.op === "step") root.dispatchEvent(new Event("harness-work"));
      if (
        run?.status !== "queued" ||
        result.limits.paused ||
        result.limits.used >= result.limits.limit
      )
        continuous = false;
      if (!quiet || changed)
        get("notice").textContent =
          body.op === "save"
            ? labelOf(result.definitions.at(-1)) + " saved."
            : continuous
              ? "Running continuously. Pause between turns."
              : "";
    } catch (error) {
      if (!mounted() || ticket !== sequence) return;
      continuous = false;
      stale = true;
      history.value = run?.id || "";
      get("notice").textContent = "";
      if (!snapshot) get("meter").textContent = "Local journal unavailable";
      get("error").textContent =
        (error.message === "409"
          ? "The workspace changed."
          : write
            ? "Command outcome unconfirmed. Check the journal before trying again."
            : "The journal could not be updated.") +
        " Refresh runs to get the latest state.";
      if (!quiet) get("error").focus();
    } finally {
      if (mounted() && ticket === sequence) {
        if (!continuous)
          document.removeEventListener("visibilitychange", onVisibility);
        if (body.op === "save") get("config").inert = false;
        busy = false;
        controls();
        if (
          !quiet &&
          !stale &&
          (document.activeElement === document.body ||
            focused === document.activeElement)
        ) {
          const next = {
            save: "goal",
            submit: "run",
            branch: "run",
            pause: "resume",
            resume: "run",
            step: continuous ? "pause" : "step",
            cancel: "status",
            decide: "status",
            authorize: "status",
            replay: "history",
          }[body.op];
          const target = next && get(next);
          if (target)
            (target.hidden || target.disabled ? get("status") : target).focus({
              preventScroll: continuous,
            });
        }
        schedule();
      }
    }
  }

  history.onchange = () => request({ op: "replay", id: history.value });
  function refresh() {
    if (!continuous) request(run ? { op: "replay", id: run.id } : {});
  }
  get("refresh").onclick = refresh;
  root.addEventListener("refresh-harness", refresh);
  root.addEventListener("sync-harness-budget", refresh);
  if (author) {
    version.onchange = () => {
      loadConfig(snapshot.definitions.find((d) => keyOf(d) === version.value));
      controls();
    };
    get("config").oninput = () => {
      syncQuotes();
      dirty = true;
      controls();
    };
    form.onsubmit = (event) => event.preventDefault();
    get("save").onclick = () => {
      const invalid = get("config").querySelector(":invalid");
      if (invalid) {
        get("config").open = true;
        invalid.reportValidity();
        return;
      }
      if (busy || continuous || stale) return;
      const config = Object.fromEntries(new FormData(form));
      if (config.dataset === "custom")
        config.quotes = Object.fromEntries(
          Object.keys(suppliers).map((name) => [
            name,
            [
              get("price-" + name).valueAsNumber,
              get("days-" + name).valueAsNumber,
            ],
          ]),
        );
      config.tools = config.tools === "on";
      config.reviewTools = config.reviewTools === "on";
      for (const [key] of numbers) config[key] = Number(config[key]);
      request({ op: "save", config });
    };
    const goal = get("goal");
    for (const button of get("empty").querySelectorAll("[data-example]")) {
      button.onclick = () => {
        goal.value = examples[Number(button.dataset.example)];
        goal.setCustomValidity("");
        goal.focus();
      };
    }
    goal.oninput = () => goal.setCustomValidity("");
    for (const op of ["submit", "branch"])
      get(op).onclick = () => {
        const text = goal.value.trim();
        goal.setCustomValidity(
          !text || new TextEncoder().encode(text).length > 512
            ? "Enter a goal of 1 to 512 UTF-8 bytes."
            : "",
        );
        if (!goal.reportValidity()) return;
        if (op === "branch") request({ op, id: run.id, goal: text });
        else {
          const [name, v] = version.value.split(":");
          request({ op, name, version: Number(v), goal: text });
        }
      };
    get("run").onclick = () => {
      continuous = true;
      document.addEventListener("visibilitychange", onVisibility);
      request({ op: "step", id: run.id });
    };
    for (const op of ["step", "pause", "resume", "cancel"])
      get(op).onclick = () => {
        if (
          op === "cancel" &&
          !confirm("Cancel run " + short(run.id) + "? This cannot be resumed.")
        )
          return;
        continuous = false;
        request({ op, id: run.id });
      };
  } else if (scope.role === "reviewer") {
    for (const id of ["allow", "refuse"])
      get(id).onclick = () => {
        if (document.hidden || run?.status !== "permission") return;
        if (id === "refuse" && !confirm("Deny this lookup and close the run?"))
          return;
        request({ op: "authorize", id: run.id, approved: id === "allow" });
      };
    get("approve").onclick = () => {
      request({ op: "decide", id: run.id, approved: true });
    };
    get("deny").onclick = () => {
      if (
        confirm(
          "Deny release for run " + short(run.id) + "? This decision is final.",
        )
      )
        request({ op: "decide", id: run.id, approved: false });
    };
  }
  request();
}
