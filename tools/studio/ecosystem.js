// Destinations are server projections. The host rechecks authority on every request.
const actions = {
  configure: "Save agent",
  prompt: "Add prompt revision",
  rollback: "Activate revision",
  ingest: "Add document",
  search: "Search knowledge",
  remember: "Save memory",
  recall: "Recall memory",
  run: "Run agent",
  evaluate: "Evaluate last run",
  deploy: "Stage evaluated agent",
  smoke: "Test staged agent",
  revert: "Revert staging",
  protocol: "Send test message",
  placement: "Schedule tasks",
  applications: "Check local applications",
  team: "Run agent team",
  connectors: "Check connector contracts",
  replay: "Replay checkpoints",
  branch: "Create offline branch",
  compare: "Compare branches",
  backup: "Back up run history",
  restore: "Verify restored copy",
  readiness: "Check readiness",
  settings: "Save lab limits",
};
const panels = {
  intelligence: Object.keys(actions).slice(0, 12),
  travel: ["replay", "branch", "compare"],
  recovery: ["backup", "restore", "readiness", "smoke", "revert"],
};
// Keep the full operation list in the directory. Individual pages show
// only related commands, and only within the host-projected panel.
const pageActions = {
  "Agent Playground": [
    "configure",
    "run",
    "evaluate",
    "deploy",
    "smoke",
    "revert",
  ],
  "Prompt Library": ["prompt", "rollback"],
  Tools: ["configure", "run"],
  "Models & Providers": ["configure", "run"],
  "Model Gateway": ["configure", "run"],
  "Knowledge Bases": ["search", "ingest"],
  Documents: ["ingest", "search"],
  "Retrieval & RAG": ["search", "run", "evaluate"],
  Memory: ["remember", "recall"],
  "Context & Sessions": ["recall", "remember"],
  Backups: ["backup", "restore", "readiness"],
  Deployment: ["readiness", "smoke", "revert"],
};
const defaults = {
  "prompt-engine": "prompt",
  knowledge: "ingest",
  retrieval: "search",
  "advanced-rag": "search",
  memory: "remember",
  "context-and-sessions": "recall",
  state: "recall",
  autonomy: "run",
  "structured-generation": "run",
};
const hints = {
  configure:
    "Choose the agent pattern, response style and lookup permission. Save before running.",
  ingest:
    "Use a unique source ID and synthetic content. This lab holds up to 16 sources.",
  rollback: "Activate a saved template. Other revisions stay available.",
  evaluate:
    "Run the agent first. Check for citations and lookup use before staging.",
  deploy:
    "Stage a passing evaluation immediately. Only the configuration and prompt enter the offline slot.",
  smoke: "Test the staged agent against a fresh access guide.",
  revert: "Restore the prior slot or clear the first staged agent.",
  compare: "Create an offline branch first. The original run stays unchanged.",
  restore:
    "Back up first. Verify a separate copy without changing the current run.",
  team: "The synthetic team stops for independent review.",
  settings:
    "The work limit cannot be lower than usage. Existing Studio services keep their own limits.",
  applications:
    "Check the same returns question in Bot and Workspace. Probe Web Network separately with a simulated peer.",
};
const modes = {
  lab: "Lab",
  studio: "Studio",
  setup: "Setup required",
  standalone: "Standalone",
};
export function mountEcosystem(root, scope, api, navigate, esc, route) {
  root.classList.toggle("eco-focused", Boolean(route?.component));
  root.innerHTML = `<div class="eco-bar"></div><div class="eco-grid">
 <section class="eco-index" aria-label="Component directory">
 <input type="search" aria-label="Find component" placeholder="Find a component">
 <select aria-label="Component group"><option value="">All groups</option></select>
 <small aria-live="polite"></small><div class="eco-list"></div></section>
 <section class="eco-detail" aria-label="Selected component"><div role="status"></div><div class="eco-body"></div></section></div>`;
  const $ = (s) => root.querySelector(s),
    query = $("input"),
    group = $("select"),
    list = $(".eco-list"),
    body = $(".eco-body"),
    status = $("[role=status]");
  let current,
    selected,
    pending = false,
    blocked = false;
  function describe(value) {
    if (value === null) return "None";
    if (typeof value !== "object") return esc(value);
    if (!Object.keys(value).length) return "None";
    if (Array.isArray(value))
      return (
        "<ul>" +
        value.map((v) => "<li>" + describe(v) + "</li>").join("") +
        "</ul>"
      );
    return (
      "<dl>" +
      Object.entries(value)
        .map(
          ([k, v]) =>
            `<div><dt>${esc(k.replace(/([a-z])([A-Z])/g, "$1 $2"))}</dt><dd>${describe(v)}</dd></div>`,
        )
        .join("") +
      "</dl>"
    );
  }
  function filter(reset = false) {
    if (!current) return;
    const term = query.value.trim().toLowerCase();
    const found = current.components.filter(
      (c) =>
        (!route?.component || c.id === route.component) &&
        (!group.value || c.group === group.value) &&
        [c.name, c.id, c.summary].some((s) => s.toLowerCase().includes(term)),
    );
    $("small").textContent =
      found.length + " of " + current.components.length + " components";
    const prior = selected;
    selected = found.find((c) => c.id === selected?.id) || found[0];
    list.innerHTML = found
      .map(
        (c) =>
          `<button data-id="${esc(c.id)}" aria-pressed="${c === selected}"><span>${esc(c.name)}</span><small>${modes[c.mode]}</small></button>`,
      )
      .join("");
    if (reset || selected !== prior) detail();
    if (reset)
      list
        .querySelector("[aria-pressed=true]")
        ?.scrollIntoView({ block: "nearest" });
  }
  query.oninput = group.onchange = () => filter();
  list.onclick = (e) => {
    const btn = e.target.closest("button");
    if (!btn || pending) return;
    selected = current.components.find((c) => c.id === btn.dataset.id);
    for (const b of list.children)
      b.setAttribute("aria-pressed", String(b === btn));
    status.textContent = "";
    detail();
    $("h2").focus();
  };
  function fields(op) {
    const { intelligence: i, settings: s } = current;
    function field(name, label, value, options) {
      const attr = `name="${name}" required`;
      const control = options
        ? `<select ${attr}>${options.map((o) => `<option ${o === value ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`
        : name === "text"
          ? `<textarea ${attr} rows="3">${esc(value)}</textarea>`
          : `<input ${attr} type="${typeof value === "number" ? "number" : "text"}" value="${esc(value)}">`;
      return `<label>${label}${control}</label>`;
    }
    switch (op) {
      case "configure":
        return (
          field("name", "Agent name", i.config.name) +
          field("pattern", "Pattern", i.config.pattern, [
            "researcher",
            "planner",
            "critic",
          ]) +
          field("model", "Simulated model", i.config.model, i.models) +
          field("tool", "Lookup tool", i.config.tool, ["enabled", "disabled"])
        );
      case "prompt":
        return field(
          "template",
          "Template with one {topic}",
          i.prompts[i.active - 1],
        );
      case "rollback":
        return field(
          "revision",
          "Prompt revision",
          i.active,
          i.prompts.map((_, j) => j + 1),
        );
      case "ingest":
        return (
          field("source", "Source ID", "policy") +
          field("format", "Document format", "text", ["text", "json", "csv"]) +
          field("text", "Document", "Access requires review.")
        );
      case "remember":
        return field("text", "Session note", "Access requires review.");
      case "search":
      case "recall":
        return field("query", "Search phrase", "access");
      case "run":
        return field("topic", "Synthetic topic", "access");
      case "team":
        return field("goal", "Team goal", "Review access", [
          "Review access",
          "Review billing",
          "Review delivery",
        ]);
      case "placement":
        return (
          field("slots", "Slots (1–4)", 2) +
          field("outage", "Simulate outage", "Yes", ["Yes", "No"])
        );
      case "branch":
        return field("budget", "Budget (100–10,000 except 1,200)", 800);
      case "settings":
        return (
          field("limit", "Work limit (1–128)", s.limit) +
          field("paused", "Pause new work", s.paused ? "Yes" : "No", [
            "Yes",
            "No",
          ])
        );
      default:
        return "";
    }
  }
  function detail() {
    if (!selected) {
      body.innerHTML = route?.component
        ? "<h2>Component unavailable</h2><p>Refresh to check this session’s access or open Ecosystem.</p>"
        : "<h2>No matches</h2><p>Clear your search or choose another group.</p>";
      return;
    }
    const { panel, target, mode, summary, name, standalone, id } = selected;
    const writable = panel && current.role === "author";
    const available = panels[panel] || [panel];
    const ops =
      writable && pageActions[route?.label]
        ? pageActions[route.label].filter((op) => available.includes(op))
        : available;
    const first = ops.includes(route?.op)
      ? route.op
      : ops.includes(defaults[id])
        ? defaults[id]
        : ops[0];
    const next = {
      run: "evaluate",
      evaluate: "deploy",
      deploy: "smoke",
      configure: "run",
      branch: "compare",
      backup: "restore",
    }[current.result?.op];
    const more =
      panel === "intelligence"
        ? { ...current.intelligence, slot: current.deployment }
        : ["travel", "recovery"].includes(panel)
          ? current.exercises
          : panel === "settings"
            ? current.settings
            : null;
    const link =
      scope.labSubmissions &&
      [
        "graph-designer",
        "workflows",
        "governance-guardrails-and-hitl",
      ].includes(id)
        ? "Submissions"
        : scope.labConnect && ["management-studio", "connect"].includes(id)
          ? "Distributed"
          : "";
    body.innerHTML = `<small>${esc(selected.group)} · ${modes[mode]}</small><h2 tabindex="-1">${esc(name)}</h2><p>${esc(summary)}</p>
 ${target ? `<button class="eco-open">Open ${esc(target.replace("bench:", ""))} →</button>` : ""}
 ${link ? `<button class="eco-related">Open ${link} →</button>` : ""}
 ${mode === "setup" ? "<p>Unavailable for this role or installation.</p>" : ""}
 ${
   writable
     ? `<form><label>Lab action<select id="eco-op">${ops.map((o) => `<option value="${o}" ${o === first ? "selected" : ""}>${actions[o]}</option>`).join("")}</select></label>
 <p class="eco-help"></p><div class="eco-fields"></div><button class="primary"></button></form>`
     : ""
 }
 ${current.result ? `<details open><summary>Last workspace result · ${esc(actions[current.result.op])}</summary>${describe(current.result.data)}${ops.includes(next) ? `<button class="eco-next">Prepare · ${actions[next]}</button>` : ""}</details>` : ""}
 ${more ? `<details><summary>Current configuration and evidence</summary>${describe(more)}</details>` : ""}
 <div class="eco-path"><small>Standalone entry point</small><code>${esc(standalone)}</code></div>
 ${current.lab ? `<details><summary>Recent workspace activity (${current.audit.length})</summary>${current.audit.map((a) => `<p>#${a.revision} · ${esc(actions[a.op])} · ${esc(a.actor)} · ${a.durationMs} ms</p>`).join("")}</details>` : ""}`;
    if (link) $(".eco-related").onclick = () => navigate("bench:" + link);
    if (target) $(".eco-open").onclick = () => navigate(target);
    if (!writable) return;
    const selector = $("#eco-op"),
      form = $("form");
    form.oninput = (event) => {
      if (event.target !== selector) form.dataset.edited = "true";
    };
    selector.onchange = () => {
      delete form.dataset.edited;
      $(".eco-help").textContent = hints[selector.value] || "";
      $(".eco-fields").innerHTML = fields(selector.value);
      $(".primary").textContent = actions[selector.value];
      $(".primary").disabled = blocked;
    };
    selector.onchange();
    if ($(".eco-next"))
      $(".eco-next").onclick = () => {
        selector.value = next;
        selector.onchange();
        selector.focus();
      };
    form.onsubmit = (e) => {
      e.preventDefault();
      if (pending || blocked) return;
      const values = Object.fromEntries(new FormData(form));
      for (const k in values) {
        if (["budget", "slots", "limit", "revision"].includes(k))
          values[k] = Number(values[k]);
        if (["paused", "outage"].includes(k)) values[k] = values[k] === "Yes";
      }
      load({ op: selector.value, revision: current.revision, fields: values });
    };
  }
  async function load(command = {}) {
    if (pending) return;
    // Keep drafts local to this mount. Never submit as a side effect of a refresh.
    const form = $("form");
    const draft = !command.op &&
      form && {
        id: selected.id,
        action: $("#eco-op").value,
        fields: form.dataset.edited ? new FormData(form) : null,
      };
    pending = true;
    root.setAttribute("aria-busy", "true");
    status.textContent = command.op
      ? "Working offline…"
      : "Reading components…";
    for (const el of root.querySelectorAll("button,input,textarea,select"))
      el.disabled = true;
    try {
      const result = await api("ecosystem", command);
      if (!root.isConnected) return;
      if (
        ["tenant", "workspace", "role"].some(
          (key) => result[key] !== scope[key],
        )
      )
        throw Error("scope");
      if (!current) {
        for (const g of new Set(result.components.map((c) => c.group)))
          group.add(new Option(g, g));
        selected = result.components.find(
          (c) =>
            c.id ===
            (route?.component ||
              (result.role === "reviewer"
                ? "management-studio"
                : "agents-sdk")),
        );
      }
      current = result;
      blocked = false;
      const s = current.settings;
      $(".eco-bar").textContent = s
        ? `${s.environment} · ${s.paused ? "Paused" : "Work units"} ${s.used} / ${s.limit} · Revision ${current.revision} · Synthetic input only`
        : "Directory only · No lab attached";
      filter(true);
      status.textContent = command.op
        ? `${actions[command.op]} completed · Revision ${current.revision}`
        : "";
      const selector = $("#eco-op");
      if (
        draft &&
        draft.id === selected?.id &&
        selector &&
        [...selector.options].some((option) => option.value === draft.action)
      ) {
        selector.value = draft.action;
        selector.onchange();
        if (draft.fields) {
          for (const field of $(".eco-fields").querySelectorAll("[name]")) {
            const value = draft.fields.get(field.name);
            if (typeof value === "string") field.value = value;
          }
          $("form").dataset.edited = "true";
          status.textContent =
            "Draft retained. Check the latest result and configuration before submitting.";
        }
      }
      if (command.op) {
        status.tabIndex = -1;
        status.focus();
      }
    } catch (err) {
      blocked = err.message !== "400";
      status.textContent = blocked
        ? err.message === "409"
          ? "Check the revision, pause state and work limit. Refresh before submitting again."
          : "Could not confirm workspace state. Refresh before continuing."
        : "Check the fields and prerequisites. Evaluate immediately after a run and stage only a passing evaluation.";
    } finally {
      pending = false;
      root.removeAttribute("aria-busy");
      for (const el of root.querySelectorAll("button,input,textarea,select"))
        el.disabled = blocked && el.matches(".primary");
    }
  }
  root.addEventListener("refresh-directory", () => load());
  load();
}
