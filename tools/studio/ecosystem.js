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
  feature: "Change lab feature",
  pool: "Save worker capacity",
  schedule: "Save schedule",
  advance: "Run next interval",
  bot: "Ask local Bot",
  workspace: "Query document",
  web: "Compare offers",
  network: "Request peer review",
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
const labActions = {
  "Worker Pools": ["pool"],
  Schedules: ["schedule", "advance"],
  "MAPLE Bot": ["bot"],
  "MAPLE Workspace": ["workspace"],
  "MAPLE Web": ["web"],
  "Web Network": ["network"],
};
const ranges = {
  east: 4,
  west: 4,
  interval: 1440,
  jobs: 12,
  budgetCents: 1000000,
  maxDays: 365,
};
function featureFor(op) {
  if (["pool", "schedule", "advance", "placement"].includes(op))
    return "scheduling";
  if (["applications", "bot", "workspace", "web", "network"].includes(op))
    return "applications";
  if (["deploy", "smoke"].includes(op)) return "staging";
}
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
  pool: "Choose one to four slots per worker. Changes apply to future placements.",
  schedule:
    "Time is virtual. Saving resets the next run from the current minute. Only Run next interval advances the clock.",
  advance:
    "Advance the virtual clock to the next due minute and schedule one batch. Each run uses one work unit.",
  bot: "Ask a question about the built-in sample documents.",
  workspace:
    "Use synthetic text only. Questions allow 500 characters within 512 UTF-8 bytes. Documents allow 4,096 bytes.",
  web: "Filter synthetic offers by budget, delivery time and approval. No order is placed.",
  network:
    "Send a topic to the simulated peer. Release stays blocked for independent review.",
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
  team: "Two offline specialists · One shared work unit per exercise",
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
  const practice = route?.label === "Agent Playground";
  let practiceTopic = "access";
  const harness = route?.label === "Agent Harness";
  const trials = [];
  root.classList.toggle("eco-harness", harness);
  root.classList.toggle("eco-practice", practice);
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
  const focused = Boolean(route?.component);
  const configKey = {
    Tools: "tool",
    "Models & Providers": "model",
    "Model Gateway": "model",
  }[route?.label];
  const task = {
    "Agent Harness": [
      "One-shot exercise",
      "Research retrieves a policy. Review verifies the handoff. The journal closes at the human review checkpoint, so this exercise cannot be resumed or approved.",
    ],
    "Agent Playground": [
      "Shared practice agent",
      "This agent uses shared documents and session notes. Managed agent references and overrides stay separate.",
    ],
    "Models & Providers": [
      "Model selection",
      "Choose the response style for this workspace’s simulated agent.",
    ],
    "Model Gateway": [
      "Model routing",
      "Set the destination model and trace a request through the local gateway.",
    ],
    Tools: [
      "Lookup access",
      "Control whether the agent can search documents and session notes.",
    ],
    "MAPLE Web": [
      "Application comparison",
      "Compare local returns answers. Inspect browser reports separately in Web Fleet.",
    ],
    Backups: [
      "Backup verification",
      "Save the original run and latest branch, then verify a restored copy.",
    ],
    Deployment: [
      "Staging verification",
      "Check local readiness and test or revert the staged agent.",
    ],
    Quotas: [
      "Lab capacity",
      "Set a work limit or pause new work in this offline workspace.",
    ],
    "Worker Pools": [
      "Worker allocation",
      "Review how an outage changes the distribution of five jobs across two workers.",
    ],
    Schedules: [
      "Scheduling simulation",
      "Inspect job placement and retries one wave at a time.",
    ],
    Adapters: [
      "Connector compatibility",
      "Inspect operation versions and field requirements for the local inventory and messaging fixtures.",
    ],
  }[route?.label];
  function fields(op) {
    const { intelligence: i, settings: s } = current;
    function field(name, label, value, options) {
      if (op === "configure" && configKey && configKey !== name) return "";
      const bounds = ranges[name] ? ` min="1" max="${ranges[name]}"` : "";
      const attr = `name="${name}" required${bounds}`;
      const control = options
        ? `<select ${attr}>${options.map((o) => `<option ${o === value ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`
        : name === "text" || name === "document"
          ? `<textarea ${attr} rows="3">${esc(value)}</textarea>`
          : `<input ${attr} type="${typeof value === "number" ? "number" : "text"}" value="${esc(value)}">`;
      return `<label>${label}${control}</label>`;
    }
    switch (op) {
      case "pool":
        return (
          field("east", "East slots", current.controls.pool.east) +
          field("west", "West slots", current.controls.pool.west)
        );
      case "schedule": {
        const { interval, jobs, paused } = current.controls.schedule;
        return (
          field("interval", "Interval in minutes (1–1,440)", interval) +
          field("jobs", "Jobs per run (1–12)", jobs) +
          field("paused", "Pause schedule", paused ? "Yes" : "No", [
            "Yes",
            "No",
          ])
        );
      }
      case "bot":
      case "workspace":
        return (
          field("question", "Question", "What is the returns policy?") +
          (op === "workspace"
            ? field(
                "document",
                "Synthetic document",
                "The returns policy requires an unused item and a receipt.",
              )
            : "")
        );
      case "web":
        return (
          field("budgetCents", "Budget in cents", 12000) +
          field("maxDays", "Maximum delivery days", 5)
        );
      case "network":
        return field("topic", "Review topic", "access", [
          "access",
          "billing",
          "delivery",
        ]);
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
        return field(
          "topic",
          "Synthetic topic",
          practice ? practiceTopic : "access",
        );
      case "team":
        return field(
          "goal",
          "Team goal",
          current.exercises.receipts.team?.goal ?? "Review access",
          ["Review access", "Review billing", "Review delivery"],
        );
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
  // The server shares one last result across pages. Persisted receipts are
  // independent snapshots and can outlive that result.
  function evidence(ops) {
    const {
      intelligence: i,
      exercises: x,
      deployment: d,
      settings: s,
      result,
    } = current;
    const label = route.label;
    const last = ops.includes(result?.op) ? result.data : null;
    const receipts = x.receipts;
    const section = (title, content) => `<h3>${esc(title)}</h3>${content}`;
    const rows = (pairs) =>
      `<dl>${pairs.map(([key, value]) => `<div><dt>${esc(key)}</dt><dd>${esc(value ?? "None")}</dd></div>`).join("")}</dl>`;
    const note = (value) => `<p>${esc(value)}</p>`;
    const slot = () =>
      section(
        "Offline slot",
        rows([
          ["Staged agent", d.active?.config.name],
          ["Revision", d.active?.revision],
          ["Template", d.active?.template],
          ["Previous agent", d.previous?.config.name],
        ]),
      );
    function report() {
      if (!last) return "";
      switch (result.op) {
        case "run":
          return section(
            "Agent response",
            note(last.output) +
              (practice && !last.sources.length
                ? note(
                    i.config.tool === "disabled"
                      ? "Choose Save agent and enable the lookup tool before running again."
                      : "No citation found. Try “access” to search the shared access guide.",
                  )
                : "") +
              rows([
                ["Trace", last.trace.join(" → ")],
                ["Citations", last.sources.join(", ") || "No citations"],
                ["Steps", last.steps],
                ["Input units", last.inputUnits],
                ["Tokens", last.tokens],
              ]),
          );
        case "evaluate":
          return section(
            last.passed ? "Evaluation passed" : "Evaluation failed",
            rows([
              ["Run revision", last.runRevision],
              ["Score", last.score],
              ["Failed checks", last.checks.join(", ") || "None"],
              ["Tokens", last.tokens],
            ]),
          );
        case "search":
          return section(
            "Search results",
            last.hits.length
              ? rows(
                  last.hits.map((h) => [
                    h.citation,
                    h.text + " · Score " + h.score.toFixed(4),
                  ]),
                )
              : note("No matches. Try another phrase."),
          );
        case "recall":
          return section(
            "Matching notes",
            last.memory.length
              ? rows(last.memory.map((m, k) => [k + 1, m]))
              : note("No notes matched this phrase."),
          );
        case "deploy":
        case "smoke":
          return section(
            "Staging check",
            rows([
              ["Fixture", last.fixture],
              ["Verified", last.verified ? "Yes" : "No"],
              ["Tokens", last.tokens],
            ]),
          );
        default:
          return "";
      }
    }
    function context() {
      switch (label) {
        case "Prompt Library":
          return section(
            "Prompt history",
            rows(
              i.prompts.map((t, j) => [
                "v" + (j + 1) + (j + 1 === i.active ? " · Active" : ""),
                t,
              ]),
            ),
          );
        case "Tools":
          return (
            section(
              "Lookup permission",
              rows([
                ["Agent", i.config.name],
                ["Lookup", i.config.tool],
                ["Sources", i.sources.length],
                ["Session notes", i.memory.length],
              ]),
            ) +
            note(
              "Lookup reads one matching passage and one session note per run.",
            )
          );
        case "Models & Providers":
          return (
            section(
              "Simulated provider",
              rows([
                ["Agent", i.config.name],
                ["Model", i.config.model],
                ["Available", i.models.join(", ")],
              ]),
            ) +
            note(
              "Detailed responses include a reminder to verify evidence. No provider credentials are used.",
            )
          );
        case "Model Gateway":
          return section(
            "Request route",
            rows([
              ["Route", i.config.name + " → " + i.config.model],
              ["Limits", i.guardrails.join(" · ")],
              ["Template", i.prompts[i.active - 1]],
            ]),
          );
        case "Agent Playground":
          return (
            section(
              "Active agent",
              rows([
                ["Agent", i.config.name + " · " + i.config.pattern],
                ["Model", i.config.model],
                ["Lookup", i.config.tool],
                ["Prompt v" + i.active, i.prompts[i.active - 1]],
              ]),
            ) + slot()
          );
        case "Memory":
        case "Context & Sessions":
          return (
            (label === "Memory"
              ? ""
              : section(
                  "Session context",
                  rows([
                    ["Agent", i.config.name],
                    ["Lookup", i.config.tool],
                    ["Prompt", i.prompts[i.active - 1]],
                  ]),
                )) +
            section(
              "Session notes",
              i.memory.length
                ? rows(i.memory.map((m, k) => [k + 1, m]))
                : note("No session notes yet."),
            )
          );
        case "Retrieval & RAG":
        case "Knowledge Bases":
        case "Documents":
          return (
            (label === "Retrieval & RAG"
              ? section(
                  "Grounding",
                  note(
                    "Lookup is " +
                      i.config.tool +
                      ". Search for evidence, then run the same topic and evaluate citations.",
                  ),
                )
              : "") +
            section(
              "Indexed sources · " + i.sources.length + " / 16",
              rows(i.sources.map((id, j) => [j + 1, id])),
            )
          );
        case "Agent Harness": {
          const team = receipts.team;
          return section(
            "Latest exercise",
            team
              ? rows([
                  ["Goal", team.goal],
                  ["Stages", team.steps.join(" → ")],
                  ["Synthetic tokens", team.spent],
                  [
                    "Checkpoint",
                    team.status === "review"
                      ? "Human review reached"
                      : team.status,
                  ],
                  ["Approved", team.approved ? "Yes" : "No"],
                  ["Output", team.output],
                ])
              : note(
                  "Choose a goal and run the team to see its stages and token use.",
                ),
          );
        }
        case "Worker Pools":
        case "Schedules": {
          const controls = current.controls;
          let state = "";
          if (controls) {
            const { pool, schedule: t } = controls;
            state =
              label === "Worker Pools"
                ? section(
                    "Worker capacity",
                    rows([
                      ["East", pool.east + " slots"],
                      ["West", pool.west + " slots"],
                      ["Total", pool.east + pool.west + " slots"],
                    ]),
                  )
                : section(
                    "Virtual clock",
                    rows([
                      ["Schedule", t.paused ? "Paused" : "Active"],
                      ["Current minute", t.minute],
                      ["Next run", t.paused ? "Paused" : "Minute " + t.next],
                      ["Interval", t.interval + " min"],
                      ["Batch", t.jobs + " jobs"],
                      ["Runs", t.runs],
                    ]),
                  );
            if (!last?.waves) return state;
          }
          if (!last)
            return section(
              "Placement exercise",
              note(
                "Five jobs share two workers, east and west. Each worker has two slots. An outage fails the first wave on east.",
              ),
            );
          const waves = last.waves;
          return (
            state +
            section(
              last.minute != null
                ? "Batch at minute " + last.minute
                : "Job placement",
              rows([
                ["Completed", last.completed + " / " + (last.jobs ?? 5)],
                ["Attempts", last.attempts],
                ["Quarantine", last.quarantine.join(", ") || "None"],
              ]),
            ) +
            (label === "Schedules"
              ? section(
                  "Execution order",
                  rows(
                    waves.map((wave, j) => [
                      "Wave " + (j + 1),
                      Object.entries(wave)
                        .map(([job, host]) => job + " → " + host)
                        .join(" · "),
                    ]),
                  ),
                )
              : section(
                  "Assignments by worker",
                  rows(
                    ["east", "west"].map((host) => [
                      host,
                      waves
                        .flatMap((w) =>
                          Object.keys(w).filter((k) => w[k] === host),
                        )
                        .join(", ") || "Idle",
                    ]),
                  ),
                ))
          );
        }
        case "Adapters":
        case "Channels":
        case "MCP Servers": {
          const c = last ?? receipts.connectors;
          if (!c)
            return section(
              "Contract check",
              note(
                "Inspect inventory lookup and messaging requirements offline. No messages are sent.",
              ),
            );
          if (label === "Channels")
            return section(
              c.channel,
              rows([
                ["Approval required", c.approvalRequired ? "Yes" : "No"],
                ["Delivery", c.delivery],
                [
                  "Operations",
                  c.channels?.join(", ") ??
                    "Run a fresh check to list operations.",
                ],
              ]),
            );
          if (label === "MCP Servers")
            return section(
              "Local inventory",
              rows([
                ["Request", "lookup · sample"],
                ["Response", c.mcp],
              ]),
            );
          return section(
            "Adapter compatibility",
            rows(
              c.catalog.map((a) => [
                a.operation,
                a.version +
                  " · " +
                  a.compatibility +
                  " · " +
                  a.fields.join(", ") +
                  (a.credential_required ? " · Credential required" : ""),
              ]),
            ),
          );
        }
        case "MAPLE Bot":
        case "MAPLE Workspace":
        case "MAPLE Web":
        case "Web Network": {
          if (current.controls && (!last || result.op !== "applications")) {
            switch (label) {
              case "MAPLE Bot":
                return section(
                  "Bot answer",
                  note(
                    last?.answer ??
                      "Ask a question to see the local answer and available citations.",
                  ),
                );
              case "MAPLE Workspace":
                return section(
                  "Document evidence",
                  last
                    ? note(last.evidence) + rows([["Source", last.source]])
                    : note("Query the document to see supporting evidence."),
                );
              case "Web Network":
                return section(
                  "Peer review",
                  last
                    ? rows([
                        ["Topic", last.topic],
                        ["State", last.state],
                        ["Released", last.released ? "Yes" : "No"],
                      ])
                    : note("No peer review result for this revision."),
                );
              case "MAPLE Web":
                return (
                  section(
                    "Synthetic offers",
                    rows([
                      ["Offer 1", "10,000 cents · 5 days · Approved"],
                      ["Offer 2", "12,500 cents · 2 days · Approved"],
                      ["Offer 3", "5,000 cents · 1 day · Unapproved"],
                    ]),
                  ) +
                  (last
                    ? section(
                        "Selection",
                        note(
                          last.winner === null
                            ? "No eligible offer"
                            : "Offer " + (last.winner + 1),
                        ),
                      )
                    : "")
                );
            }
          }
          if (!last)
            return section(
              "Application checks",
              note(
                "Compare local returns answers and inspect the simulated peer review boundary.",
              ),
            );
          const { network, workspace, bot } = last;
          const answer = section(
            "Bot answer",
            note(
              bot.available
                ? bot.answer
                : "Bot unavailable in this installation.",
            ),
          );
          const stages = section(
            "Workspace evidence",
            note(workspace.evidence) +
              rows(
                workspace.stages.map((a) => [
                  a.agent,
                  a.detail +
                    " · " +
                    a.tokens +
                    " tokens · " +
                    (a.passed ? "Passed" : "Failed"),
                ]),
              ),
          );
          if (label === "MAPLE Bot") return answer;
          if (label === "MAPLE Workspace") return stages;
          if (label === "MAPLE Web")
            return (
              section(
                "Local application comparison",
                note(
                  "What is the returns policy? This exercise does not launch a browser agent.",
                ),
              ) +
              answer +
              stages
            );
          return section(
            "Simulated network",
            network.available
              ? rows([
                  ["Peer", network.peer],
                  ["State", network.state],
                  ["Released", network.released ? "Yes" : "No"],
                ])
              : note("Network fixture unavailable."),
          );
        }
        case "Time Travel": {
          const { branch: b, checkpoints } = x,
            { compare: c, replay: r } = receipts;
          return (
            section("Checkpoints", note(checkpoints.join(" → "))) +
            (r ? section("Original draft", note(r.state.draft)) : "") +
            section(
              "Offline branch",
              b
                ? rows([
                    ["Budget", b.budget],
                    ["Supplier", b.selected],
                    ["Draft", b.draft],
                  ])
                : note(
                    "No branch yet. Change the original budget of 1,200 to compare suppliers.",
                  ),
            ) +
            (c
              ? section(
                  "Original → branch",
                  rows(
                    ["supplier", "price", "days", "tokens", "costNusd"].map(
                      (k) => [
                        k,
                        (c.baseline[k] ?? "None") +
                          " → " +
                          (c.candidate[k] ?? "None"),
                      ],
                    ),
                  ),
                )
              : "")
          );
        }
        case "Backups":
        case "Deployment": {
          const { backup: b, restore: r, readiness: a } = receipts;
          return (
            (label === "Deployment"
              ? slot()
              : section(
                  "Run history copy",
                  rows([
                    [
                      "Backup",
                      b ? b.runs + " runs · " + b.bytes + " bytes" : "None",
                    ],
                    ["Restore", r?.verified ? "Verified" : "Unverified"],
                    ["Restored draft", r?.latest.draft],
                  ]),
                )) +
            (a
              ? section(
                  "Readiness checks",
                  rows([
                    ["Python", a.python ? "Ready" : "Unavailable"],
                    [
                      "Private storage",
                      a.privateStorage ? "Ready" : "Unavailable",
                    ],
                    ["Word count", a.wordCount ? "Ready" : "Unavailable"],
                    ["Journal", a.journal],
                    ["Restore", a.restoreVerified ? "Verified" : "Unverified"],
                    ["Deployment", a.deployment],
                  ]),
                )
              : "")
          );
        }
        case "Quotas":
          return section(
            "Work budget",
            `<meter aria-label="Work units used" value="${s.used}" max="${s.limit}"></meter>` +
              rows([
                ["Work", s.paused ? "Paused" : "Active"],
                ["Used", s.used],
                ["Remaining", s.limit - s.used],
                ["Limit", s.limit],
              ]),
          );
        default:
          return "";
      }
    }
    return report() + context();
  }
  // Only pair a goal with a revision while the matching audit entry still exists.
  function exerciseLog() {
    if (!trials.length) return "";
    return `<div class="team-log"><h3>Exercise history</h3>
      <p>Last eight receipts seen on this page. Choosing a goal does not run it.</p>
      <ol>${trials
        .map(
          ({ revision, goal, spent, durationMs }) =>
            `<li><span>#${esc(revision)} · ${esc(goal)}</span><span>${esc(spent)} tokens · ${esc(durationMs)} ms</span>
        <button type="button" data-trial="${esc(revision)}" aria-label="Use goal from exercise ${esc(revision)}">Use goal</button></li>`,
        )
        .join("")}</ol></div>`;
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
    if (
      writable &&
      current.controls &&
      focused &&
      ["placement", "applications"].includes(panel)
    ) {
      ops.unshift(...(labActions[route.label] ?? []));
    }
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
    const activity =
      current.audit?.filter((a) => !focused || ops.includes(a.op)) ?? [];
    const editor = writable
      ? `<form><label ${ops.length === 1 && focused ? "hidden" : ""}>${focused ? "Choose action" : "Lab action"}<select id="eco-op">${ops.map((o) => `<option value="${o}" ${o === first ? "selected" : ""}>${actions[o]}</option>`).join("")}</select></label>
 <p class="eco-help"></p><div class="eco-fields"></div><button class="primary"></button></form>`
      : "";
    if (focused) {
      const [title, description] = (current.controls &&
        {
          "MAPLE Web": [
            "Offer selection",
            "Compare approved local offers or run the cross-application check.",
          ],
          "MAPLE Workspace": [
            "Document query",
            "Test the local evidence lookup against a synthetic document.",
          ],
          "MAPLE Bot": [
            "Local question",
            "Search the sample corpus in this workspace.",
          ],
          "Web Network": [
            "Peer review",
            "Exercise an offline handoff with a simulated partner.",
          ],
          Schedules: [
            "Virtual schedule",
            "Configure a batch and run intervals manually. No background jobs run.",
          ],
        }[route.label]) ||
        task || [name, summary];
      body.innerHTML = `<h2 tabindex="-1">${esc(title)}</h2><p>${esc(description)}</p>
      ${writable ? `<div class="eco-task">${editor}<div class="eco-evidence">${evidence(ops)}</div></div>` : `<p>${current.lab ? "Read-only access. Only authors can run this exercise." : "This workspace has no lab attached."}</p>`}
      ${harness && writable ? exerciseLog() : ""}
      <details><summary>Recent activity (${activity.length})</summary>${activity.map((a) => `<p>#${a.revision} · ${esc(actions[a.op])} · ${a.durationMs} ms</p>`).join("") || "<p>No recent activity for this page.</p>"}</details>`;
    } else
      body.innerHTML = `<small>${esc(selected.group)} · ${modes[mode]}</small><h2 tabindex="-1">${esc(name)}</h2><p>${esc(summary)}</p>
 ${target ? `<button class="eco-open">Open ${esc(target.replace("bench:", ""))} →</button>` : ""}
 ${link ? `<button class="eco-related">Open ${link} →</button>` : ""}
 ${mode === "setup" ? "<p>Unavailable for this role or installation.</p>" : ""}
 ${editor}
 ${current.result ? `<details open><summary>Last workspace result · ${esc(actions[current.result.op])}</summary>${describe(current.result.data)}${ops.includes(next) ? `<button class="eco-next">Prepare · ${actions[next]}</button>` : ""}</details>` : ""}
 ${more ? `<details><summary>Current configuration and evidence</summary>${describe(more)}</details>` : ""}
 <div class="eco-path"><small>Standalone entry point</small><code>${esc(standalone)}</code></div>
 ${current.lab ? `<details><summary>Recent workspace activity (${current.audit.length})</summary>${current.audit.map((a) => `<p>#${a.revision} · ${esc(actions[a.op])} · ${esc(a.actor)} · ${a.durationMs} ms</p>`).join("")}</details>` : ""}`;
    if (!focused && link)
      $(".eco-related").onclick = () => navigate("bench:" + link);
    if (!focused && target) $(".eco-open").onclick = () => navigate(target);
    if (!writable) return;
    const selector = $("#eco-op"),
      form = $("form");
    if (harness)
      for (const btn of body.querySelectorAll("[data-trial]")) {
        btn.onclick = () => {
          const trial = trials.find(
            (t) => String(t.revision) === btn.dataset.trial,
          );
          const goal = form.elements.namedItem("goal");
          goal.value = trial.goal;
          form.dataset.edited = "true";
          goal.focus();
        };
      }
    form.oninput = (event) => {
      if (event.target !== selector) form.dataset.edited = "true";
    };
    selector.onchange = () => {
      delete form.dataset.edited;
      const op = selector.value;
      const workBlocked =
        focused &&
        [
          "run",
          "team",
          "applications",
          "advance",
          "bot",
          "web",
          "network",
          "workspace",
          "protocol",
          "placement",
          "branch",
          "evaluate",
          "deploy",
          "smoke",
        ].includes(op) &&
        (current.settings.paused ||
          current.settings.used >= current.settings.limit);
      const feature = featureFor(op);
      const featureOff =
        feature && current.controls?.features[feature] === false;
      const reason = featureOff
        ? `The ${feature} feature is disabled. Open Settings → Feature Controls to enable it.`
        : workBlocked
          ? "Work is paused or the limit has been reached. Review Quotas before continuing."
          : focused &&
            {
              advance:
                current.controls?.schedule.paused &&
                "Save the schedule with pause set to No before advancing.",
              evaluate:
                current.result?.op !== "run" &&
                "Run the agent immediately before evaluating.",
              deploy:
                (current.result?.op !== "evaluate" ||
                  !current.result.data.passed) &&
                "Stage immediately after a passing evaluation.",
              smoke:
                !current.deployment.active &&
                "Stage an agent in Agent Playground first.",
              revert:
                !current.deployment.active &&
                "There is no staged agent to revert.",
              compare:
                !current.exercises.branch &&
                "Create a branch to compare it with the original.",
              restore:
                !current.exercises.backedUp && "Back up the run history first.",
            }[op];
      $(".eco-help").textContent =
        reason ||
        (configKey && op === "configure"
          ? "Save this setting for the shared lab agent before running a test."
          : practice && op === "run"
            ? "Try “access” for a cited response. Each run uses one shared work unit."
            : focused && op === "evaluate"
              ? "Check this run for citations and lookup use before staging."
              : hints[op]) ||
        "";
      if (featureOff) {
        const settings = document.createElement("button");
        settings.type = "button";
        settings.textContent = "Open Feature Controls";
        settings.onclick = () => navigate("page:Feature Controls");
        $(".eco-help").append(" ", settings);
      }
      $(".primary").toggleAttribute("data-unavailable", Boolean(reason));
      $(".eco-fields").innerHTML = fields(selector.value);
      if (practice) {
        $(".practice-evaluate")?.remove();
        const topic = form.elements.namedItem("topic");
        if (topic) {
          topic.oninput = () => {
            practiceTopic = topic.value;
            topic.setCustomValidity(
              !topic.value.trim() ||
                new TextEncoder().encode(topic.value).length > 128
                ? "Enter a topic of 1 to 128 UTF-8 bytes."
                : "",
            );
          };
          topic.oninput();
          if (
            current.result?.op === "run" &&
            ops.includes("evaluate") &&
            !reason
          ) {
            const evaluate = document.createElement("button");
            evaluate.type = "button";
            evaluate.className = "practice-evaluate";
            evaluate.textContent = actions.evaluate;
            evaluate.onclick = () => {
              if (pending || blocked) return;
              selector.value = "evaluate";
              selector.onchange();
              form.requestSubmit();
            };
            form.append(evaluate);
          }
        }
        const nameField = form.elements.namedItem("name");
        if (nameField) {
          nameField.pattern = "[A-Za-z0-9][A-Za-z0-9_.\\-]{0,63}";
          nameField.title =
            "Start with a letter or digit. Use up to 64 letters, digits, dots, underscores or hyphens.";
        }
      }
      $(".primary").textContent = actions[selector.value];
      $(".primary").disabled = blocked || Boolean(reason);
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
      if (pending || blocked || $(".primary").disabled) return;
      const values = Object.fromEntries(new FormData(form));
      if (selector.value === "configure" && configKey)
        Object.assign(values, current.intelligence.config, {
          [configKey]: values[configKey],
        });
      for (const k in values) {
        if (
          Object.hasOwn(ranges, k) ||
          ["budget", "slots", "limit", "revision"].includes(k)
        )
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
      if (harness && result.role === "author" && result.lab) {
        const team = result.exercises.receipts.team;
        const entry = result.audit.find((row) => row.op === "team");
        if (
          team &&
          entry &&
          !trials.some((t) => t.revision === entry.revision)
        ) {
          trials.unshift({
            revision: entry.revision,
            durationMs: entry.durationMs,
            goal: team.goal,
            spent: team.spent,
          });
          if (trials.length > 8) trials.pop();
        }
      }
      current = result;
      if (command.op && practice)
        root.dispatchEvent(new Event("practice-complete"));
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
            if (typeof value === "string") {
              field.value = value;
              if (practice && field.name === "topic") field.oninput();
            }
          }
          $("form").dataset.edited = "true";
          status.textContent =
            "Draft retained. Check the latest result and configuration before submitting.";
        }
      }
      if (command.op === "team" && harness) {
        root.dispatchEvent(new Event("exercise-complete"));
        status.textContent =
          "Exercise finished · " + command.fields.goal + " · Output withheld";
      }
      if (command.op && focused && selector) {
        if (
          ["bot", "workspace", "network", "web"].includes(command.op) &&
          selector.value === command.op
        ) {
          for (const field of $(".eco-fields").querySelectorAll("[name]"))
            field.value = command.fields[field.name];
        }
        const next = {
          schedule: current.controls?.schedule.paused ? "schedule" : "advance",
          advance: "advance",
          pool: "placement",
          run: practice ? "run" : "evaluate",
          evaluate: current.result?.data.passed ? "deploy" : "run",
          deploy: "smoke",
          configure: "run",
          branch: "compare",
          backup: "restore",
          restore: "readiness",
          ingest: "search",
          remember: "recall",
          search: "run",
          replay: "branch",
        }[command.op];
        if ([...selector.options].some((o) => o.value === next)) {
          selector.value = next;
          selector.onchange();
          if (next === "run" && command.fields.query)
            $('[name="topic"]').value = command.fields.query;
        }
      }
      if (command.op) {
        status.tabIndex = -1;
        if (practice && command.op === "run") {
          const response = $(".eco-evidence h3");
          response.tabIndex = -1;
          response.focus({ preventScroll: true });
          response.scrollIntoView({ block: "nearest" });
        } else status.focus();
      }
    } catch (err) {
      blocked = (harness && !command.op) || err.message !== "400";
      status.textContent = harness
        ? blocked
          ? "Exercise state unconfirmed. Refresh and check the latest receipt before running again."
          : "Choose one of the listed team goals."
        : blocked
          ? err.message === "409"
            ? ["bot", "workspace", "network", "web"].includes(command.op)
              ? "Check the local application, feature settings and work limit. Refresh before submitting again."
              : "Check the revision, pause state and work limit. Refresh before submitting again."
            : "Could not confirm workspace state. Refresh before continuing."
          : ["bot", "workspace", "network", "web"].includes(command.op)
            ? "Check the application inputs and text limits, then try again."
            : "Check the fields and prerequisites. Evaluate immediately after a run and stage only a passing evaluation.";
    } finally {
      pending = false;
      root.removeAttribute("aria-busy");
      for (const el of root.querySelectorAll("button,input,textarea,select"))
        el.disabled =
          el.matches("[data-unavailable]") ||
          (blocked && el.matches(".primary"));
      if (syncPending) {
        syncPending = false;
        if (root.isConnected && !blocked) void load();
      }
    }
  }
  let syncPending = false;
  root.addEventListener("refresh-directory", () => {
    if (pending && (practice || harness)) syncPending = true;
    else void load();
  });
  load();
}

// Build owns a single shared draft. Registry rows are separate read-only observations.
export function mountAgentBuild(root, scope, api, esc) {
  root.className = "panel agent-build";
  if (scope.role !== "author") {
    root.innerHTML =
      '<p class="pad">Shared draft · Registration access only. A lab author can edit and stage this separate practice agent.</p>';
    return;
  }
  root.innerHTML =
    '<div class="draft-body"></div><div class="draft-message" role="status" tabindex="-1"></div>';
  const body = root.firstElementChild,
    status = root.lastElementChild;
  let state,
    pending = false,
    topic = "access",
    testedTopic;
  const button = (op, label, primary = false) =>
    `<button type="button" data-build="${op}" class="${primary ? "primary" : ""}">${label}</button>`;
  const description = (c) =>
    esc(c.pattern) + " · " + esc(c.model) + " · Lookup " + esc(c.tool);
  const stamp = (slot) =>
    slot
      ? esc(slot.config.name) + " · Revision " + esc(slot.revision)
      : "Empty slot";
  const select = (label, key, list) =>
    `<label>${label}<select name="${key}">${list.map((v) => `<option ${state.intelligence.config[key] === v ? "selected" : ""}>${v}</option>`).join("")}</select></label>`;
  function editor(config) {
    return `<form data-command="configure"><div class="draft-fields">
    <label>Agent name<input name="name" required maxlength="64" pattern="[A-Za-z0-9][A-Za-z0-9_.\\-]*" title="Start with a letter or digit. Use letters, digits, dots, underscores or hyphens." value="${esc(config.name)}"></label>
    ${select("Agent pattern", "pattern", ["researcher", "planner", "critic"])}
    ${select("Simulated response", "model", ["concise", "detailed"])}
    ${select("Knowledge lookup", "tool", ["enabled", "disabled"])}</div>
    <p>Saving replaces this shared draft and resets its evaluation. The staged copy stays unchanged.</p>
    <div class="actions"><button class="primary">Save draft</button>${button("cancel", "Cancel")}</div></form>`;
  }
  function evidence() {
    const { op, data } = state.result || {};
    if (op === "run")
      return `<h3>Test result · Run ${state.revision}${testedTopic ? " · " + esc(testedTopic) : ""}</h3><p>${esc(data.output)}</p><p>${esc(data.tokens)} synthetic tokens · ${esc(data.trace.join(" → "))}</p>`;
    if (op === "evaluate")
      return `<h3>Evaluation evidence</h3><p>Run ${esc(data.runRevision)} · ${testedTopic ? esc(testedTopic) + " · " : ""}${data.passed ? "Lookup and citations verified." : "Enable lookup and test a topic with matching evidence, such as access."}</p>`;
    if (["deploy", "smoke"].includes(op) && data.verified)
      return `<h3>Smoke test passed</h3><p>Revision ${esc(data.revision)} · ${esc(data.fixture)} · ${esc(data.tokens)} synthetic tokens</p>`;
    return "";
  }
  function render(mode = "", focus = false) {
    const {
      intelligence: i,
      deployment: { active, previous },
      settings: s,
      result,
      revision,
    } = state;
    const template = i.prompts[i.active - 1];
    s.used = Math.max(s.used, Number(root.parentElement.dataset.used || 0));
    const budget = s.paused || s.used >= s.limit;
    const staging = state.controls?.features.staging === true;
    const passed = result?.op === "evaluate" && result.data.passed;
    const evaluate = result?.op === "run";
    const review = mode === "review",
      revert = mode === "rollback";
    const canStage = passed && staging && !budget;
    let content;
    if (mode === "edit") content = editor(i.config);
    else if (review || revert) {
      const target = review
        ? { config: i.config, revision, template }
        : previous;
      content = `<h3>${review ? "Stage evaluated draft?" : "Revert staging?"}</h3>
      <p>Current · ${stamp(active)}</p>${review ? `<p>Evaluated run ${esc(result.data.runRevision)}${testedTopic ? " · " + esc(testedTopic) : ""}</p>` : ""}<p>After confirmation · ${stamp(target)}</p>
      ${target ? `<p>${description(target.config)} · ${esc(target.template)}</p>` : ""}
      <p>${review ? "Copies configuration and prompt only. Runs a fresh access check before replacing the slot." : "This uses the single rollback point. The shared draft stays unchanged."}</p>
      <div class="actions">${button(review ? "deploy" : "revert", review ? "Confirm staging" : "Confirm revert", true)}${button("cancel", "Cancel")}</div>`;
    } else {
      const matchesSlot = active && active.template === template &&
        Object.entries(i.config).every(([key, value]) => active.config[key] === value);
      const phase = passed
        ? "Evaluation passed"
        : evaluate
          ? "Awaiting evaluation"
          : result?.op === "evaluate"
            ? "Evaluation failed"
            : active
              ? matchesSlot ? "Matches staging" : "Differs from staging"
              : "Draft";
      const next = canStage
        ? button("review", "Review staging", true)
        : evaluate && !budget
          ? button("evaluate", "Evaluate run", true)
          : "";
      content = `<div class="draft-columns"><section><div class="head"><div class="row"><h3>${esc(i.config.name)}</h3><span class="chip ${passed ? "good" : phase === "Evaluation failed" ? "amber" : "blue"}">${phase}</span></div>${button("edit", "Edit draft")}</div>
      <p>${description(i.config)}</p><p>Prompt ${esc(i.active)} · ${esc(template)}</p>
      <form data-command="run" class="draft-run"><label>${evaluate || passed ? "Next test topic" : "Test topic"}<input name="topic" maxlength="128" required value="${esc(topic)}"></label>
      <button ${budget ? "disabled" : ""} class="${next ? "" : "primary"}">Run test</button>${next}</form>
      </section><section><h3>Offline staging</h3><strong>${stamp(active)}</strong>
      ${
        active
          ? `<p>${description(active.config)} · ${esc(active.template)}</p><p>Rollback target · ${stamp(previous)}</p><div class="actions">${staging && !budget ? button("smoke", "Test staged agent") : ""}${button("rollback", "Revert staging")}</div>`
          : "<p>Run a test, then evaluate its citations before staging. Registered agents stay unchanged.</p>"
      }
      ${!staging ? "<p>Staging disabled in Settings → Feature Controls.</p>" : ""}
      ${budget ? "<p>Work paused or budget exhausted. Check Settings → Quotas.</p>" : ""}
      </section></div>${evidence()}`;
    }
    body.innerHTML = `<div class="head"><h2>Shared draft</h2><span>Practice agent · <span data-agent-usage>${s.used}</span> / ${s.limit} shared work units · Revision ${revision}</span></div>${content}`;
    if (focus)
      body
        .querySelector(
          mode === "edit"
            ? "input"
            : review || revert
              ? "[data-build=cancel]"
              : "[data-build=edit]",
        )
        ?.focus();
  }
  async function request(op, fields = {}) {
    if (pending) return;
    pending = true;
    body.inert = true;
    root.setAttribute("aria-busy", "true");
    status.textContent = op ? "Working offline…" : "Loading shared draft…";
    try {
      const result = await api(
        "ecosystem",
        op ? { op, revision: state.revision, fields } : {},
      );
      if (!root.isConnected) return;
      if (
        ["tenant", "workspace", "role"].some(
          (key) => scope[key] !== result[key],
        )
      )
        throw Error();
      if (
        !result.lab ||
        !result.components.some(
          (c) => c.id === "agents-sdk" && c.panel === "intelligence",
        )
      ) {
        body.replaceChildren();
        status.textContent =
          "Registration access only. No writable agent lab is attached.";
        return;
      }
      if (
        !Number.isSafeInteger(result.revision) ||
        (op &&
          (result.revision !== state.revision + 1 || result.result?.op !== op))
      )
        throw Error();
      if (op === "run") testedTopic = fields.topic;
      else if (op !== "evaluate" && op !== "deploy") testedTopic = undefined;
      state = result;
      body.inert = false;
      render();
      status.textContent =
        {
          configure: "Draft saved.",
          run: "Test completed. Evaluate this run before starting another.",
          evaluate: result.result?.data.passed
            ? "Review the evaluated configuration before staging."
            : "Review the failed checks.",
          deploy: "Staged offline.",
          smoke: "Staged agent tested.",
          revert: "Staging reverted.",
        }[op] || "";
      if (op) {
        const next = {
          configure: "[name=topic]",
          run: "[data-build=evaluate]",
          evaluate: "[data-build=review]",
          deploy: "[data-build=smoke]",
        }[op];
        ((next && body.querySelector(next)) || status).focus();
      }
    } catch (error) {
      if (!root.isConnected) return;
      const invalid = op && error.message === "400";
      if (!invalid) {
        const form = body.querySelector("form[data-command=configure]");
        body.replaceChildren();
        if (form) {
          for (const el of form.elements) el.disabled = true;
          body.append(form);
        }
        state = null;
      }
      status.textContent = invalid
        ? "Check the fields and prerequisites. Test topics allow 128 UTF-8 bytes."
        : !op
          ? "Draft unavailable."
          : error.message === "409"
            ? "Draft changed elsewhere or a limit was reached."
            : "Change unconfirmed. Check the current draft before trying again.";
      if (!invalid)
        status.insertAdjacentHTML(
          "beforeend",
          " Reloading discards unsaved edits. " +
            button("reload", "Reload draft"),
        );
      status.focus();
    } finally {
      body.inert = false;
      root.removeAttribute("aria-busy");
      pending = false;
    }
  }
  root.onclick = (e) => {
    const op = e.target.closest("[data-build]")?.dataset.build;
    if (!op || pending) return;
    if (op === "reload") return request();
    if (!state) return;
    if (["edit", "review", "rollback", "cancel"].includes(op)) {
      status.textContent = "";
      render(op, true);
    } else request(op);
  };
  root.oninput = (e) => {
    if (e.target.name === "topic") topic = e.target.value;
  };
  root.onsubmit = (e) => {
    e.preventDefault();
    if (!pending && state)
      request(
        e.target.dataset.command,
        Object.fromEntries(new FormData(e.target)),
      );
  };
  request();
}
