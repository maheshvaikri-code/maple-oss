// A map of entry points, never a claim that a provider is connected or healthy.
export function capabilities({ role, control }) {
  const fleet = control ? "Control Center" : "";
  const policy = role === "author" ? "Draft grants and rules for independent review." : "Inspect published grants and rules.";
  const review = role === "reviewer" ? "Approve or reject pending policy changes." : "Inspect proposals and their review status.";
  return [
    ["Agents", "Agent registry", "Find agents by ID, advertised capability or lease status.", "Agents"],
    ["Workflows", "Run history", "Inspect execution stages, approval queues and older runs.", "Workbench"],
    ["Operations", "Project monitoring", "Investigate health, incidents and monitoring sources.", "Operations"],
    ["Observe", "Traces and usage", "Inspect retained spans, tokens and cost when a ledger is configured.", "Operations"],
    ["Governance", "Access policy", policy, "Access policy"],
    ["Governance", "Human review", review, "Review inbox"],
    ["Governance", "Decision audit", "Inspect retained policy decisions and export aggregate evidence.", "Audit"],
    ["Operations", "Fleet monitoring", "Compare cluster history and service targets in a fleet session.", fleet, "Fleet session"],
    ["Operations", "Notification delivery", "Check alerts and delivery history with the delivery profile.", fleet, "Fleet session"],
    ["Agents", "Placement and quotas", "Inspect scheduler capacity when a scheduler is configured.", fleet, "Fleet session"],
    ["Agents", "Pool lifecycle", "Check controller leases and reviewed pool changes in lifecycle mode.", fleet, "Fleet session"],
    ["Identity", "Organizations and users", "Manage membership, roles and approvals in Directory administration.", "", "Directory session"],
    ["Identity", "Sign-in and provisioning", "Configure MFA, OIDC and SCIM with the identity and directory tools."],
    ["Core", "Agent communication", "Use the SDK for messages, capabilities, routing and resource coordination."],
    ["Core", "Mailbox protocol", "Check structured AgentInbox and WorkBox addresses.", "Workbench"],
    ["Core", "Transport and discovery", "Configure brokers, NATS, registration and secure transport in the runtime."],
    ["Core", "Shared state", "Use state and persistence APIs for agent memory and recovery."],
    ["Workflows", "Workflow submission", "Submit durable workflows with a client and retain the receipt."],
    ["Workflows", "Graph design", "Build and validate workflow graphs in Graph Designer.", role === "author" ? "Workbench" : ""],
    ["Workflows", "Runtime guardrails", "Attach policy checks to execution boundaries in the runtime."],
    ["Harness", "Scenario testing", "Test agent output, approvals and costs with Harness fixtures. Hosts configure skills and hooks separately.", role === "author" ? "Workbench" : ""],
    ["Observe", "Agent and workflow evaluation", "Inspect recorded scores, latency, cost and usage.", "Workbench"],
    ["Connect", "Connector catalog", "Search built-in Connect operations and approval requirements.", "Workbench"],
    ["Connect", "Messaging channels", "Use the WhatsApp and Telegram adapters with approved channel configuration."],
    ["Bot", "Site assistants", "Try the built-in sample corpus if MAPLE Bot is installed.", role === "author" ? "Workbench" : ""],
    ["Web", "Browser agents", "Inspect a local MAPLE Web Observe export.", "Workbench"],
    ["Integrations", "Models and tools", "Configure LLM providers and MCP bridges in their respective runtimes."],
    ["Operations", "Backup and restore", "Compare two recovery manifests with independent digests.", "Workbench"],
    ["Recovery", "Gateway and writer failure", "Exercise disposable PostgreSQL clusters with studio_recovery_drill.", "", "Lab only"],
    ["Recovery", "Multi-site handoff", "Rehearse supervised fencing and replica recovery with studio_multisite_drill.", "", "Lab only"],
  ].map(([area, name, description, target, other = "Separate tool"]) => ({
    area, name, description, target, scope: !target ? other : (target === "Control Center" && name !== "Fleet monitoring") || area === "Observe" ? "Check setup" : "In Studio",
  }));
}

// Stable workspace routes. This describes navigation, never permission.
const sections = [
  [
    "Home",
    "Overview",
    [
      ["Overview", "Overview"],
      ["Activity", "bench:Timeline"],
      ["Notifications", "context"],
    ],
  ],
  [
    "Build",
    "Workbench",
    [
      ["Agents", "Agents"],
      ["Agent Playground", "eco:agents-sdk:run"],
      ["Agent Harness", "eco:agent-harness"],
      ["Graph Designer", "bench:Routes"],
      ["Workflows", "bench:Builder"],
      ["Prompt Library", "eco:prompt-engine"],
      ["Tools", "eco:tool-sdk"],
      ["Skills, Hooks & Plugins", "bench:Extensions"],
      [
        "Guardrails",
        "Access policy",
        "Review access rules and the policy governing this tenant.",
      ],
    ],
  ],
  [
    "Intelligence",
    "agent",
    [
      ["Models & Providers", "eco:llm"],
      ["Model Gateway", "eco:model-gateway"],
      ["Knowledge Bases", "eco:knowledge:search"],
      ["Documents", "eco:knowledge:ingest"],
      ["Retrieval & RAG", "eco:advanced-rag"],
      ["Memory", "eco:memory"],
      ["Context & Sessions", "eco:context-and-sessions"],
    ],
  ],
  [
    "Execution",
    "Workflows",
    [
      [
        "Running Agents",
        "Agents",
        "Registrations with active leases. A lease alone does not prove that a task is running.",
      ],
      ["Workflow Runs", "Workflows"],
      ["Distributed Runtime", "bench:Distributed"],
      ["Worker Pools", "eco:agent-pools"],
      ["Schedules", "eco:scheduler"],
      ["Tasks & Queues", "bench:Run history"],
      [
        "Durable State",
        "bench:Run history",
        "Inspect persisted stages and task outcomes for a run.",
      ],
      ["Time Travel", "eco:time-travel"],
    ],
  ],
  [
    "Integrations",
    "Agents",
    [
      ["Connectors", "bench:Connect"],
      ["MCP Servers", "eco:mcp"],
      ["Channels", "eco:messaging-channels"],
      ["Mailbox", "bench:Mailbox"],
      ["Web Network", "eco:web-network"],
      ["Adapters", "eco:adapters"],
    ],
  ],
  [
    "Applications",
    "Ecosystem",
    [
      ["MAPLE Bot", "eco:bot"],
      ["MAPLE Workspace", "eco:workspace"],
      ["MAPLE Web", "eco:web"],
      [
        "Web Fleet",
        "bench:Web report",
        "Inspect browser evidence. Fleet administration uses a separate session.",
      ],
    ],
  ],
  [
    "Quality",
    "Audit",
    [
      ["Observe", "Operations"],
      ["Evals", "bench:Evals & Observe"],
      ["Test Harness", "bench:Graph lab"],
      [
        "Benchmarks",
        "bench:Comparison",
        "Compare recorded results from the project.",
      ],
      [
        "Cost & Tokens",
        "bench:Trends",
        "Review usage and cost in historical observation windows.",
      ],
    ],
  ],
  [
    "Operations",
    "Operations",
    [
      ["Infrastructure", "Control Center"],
      ["Health", "Operations"],
      ["Incidents", "bench:Incidents"],
      ["Recovery", "bench:Recovery"],
      ["Backups", "eco:monitoring-and-operations:backup"],
      [
        "Deployment",
        "eco:monitoring-and-operations:readiness",
        "Inspect readiness or test a staged agent. Stage from Agent Playground after a passing evaluation.",
      ],
    ],
  ],
  [
    "Governance",
    "Access policy",
    [
      ["Organizations", "context"],
      ["Users & Roles", "context"],
      ["Authentication", "context"],
      ["Access Policies", "Access policy"],
      ["Human Approvals", "Review inbox"],
      ["Audit Logs", "Audit"],
      [
        "Compliance",
        "Audit",
        "Review retained decision counts. Export the scoped evidence for an independent assessment.",
      ],
    ],
  ],
  [
    "Settings",
    "Capabilities",
    [
      ["Environments", "context"],
      [
        "Secrets",
        "bench:Distributed",
        "Review binding metadata. Secret values stay outside Studio.",
      ],
      ["Quotas", "eco:management-studio"],
      ["Feature Controls", "context"],
    ],
  ],
];

const restricted = {
  "bench:Builder": "workflows",
  "bench:Routes": "graph-designer",
  "bench:Graph lab": "test-harness",
};
export function destination(label, data) {
  for (const [group, , entries] of sections) {
    const item = entries.find(([name]) => name === label);
    if (!item) continue;
    let [, target, description] = item;
    if (label === "Workflows" && data.productionRuntime)
      target = "bench:Registered";
    if (target === "Control Center" && !data.control) target = "context";
    if (target === "bench:Builder" && data.role === "reviewer" && data.labSubmissions)
      target = "bench:Submissions";
    if (data.role !== "author" && restricted[target] && !(target === "bench:Routes" && (data.labGraph || data.graphRuntime)))
      target = "eco:" + restricted[target];
    const [, component, op] = target.split(":");
    return {
      label,
      group,
      description,
      target: target.startsWith("eco:") ? "Ecosystem" : target,
      component,
      op,
    };
  }
}

export function navigation(nav, active, count, icon, esc) {
  const marker = active?.label || "";
  if (nav.dataset.selection === marker && nav.dataset.count === String(count))
    return;
  nav.dataset.selection = marker;
  nav.dataset.count = String(count);
  nav.className = "studio-tree";
  nav.innerHTML = `<button class="tree-toggle" aria-expanded="false" aria-controls="tree-body">${icon("Capabilities")} Browse Studio</button>
 <div id="tree-body"><label class="tree-search"><input type="text" placeholder="Find a page" aria-label="Find a page" autocomplete="off"></label>
 <div class="tree-groups">${sections
   .map(
     ([
       group,
       symbol,
       entries,
     ]) => `<details ${group === (active?.group || "Home") ? "open" : ""}>
 <summary>${icon(symbol)}${group}</summary>
 ${entries.map(([label]) => `<a href="#main" data-action="page:${esc(label)}" ${label === marker ? 'aria-current="page"' : ""}>${esc(label)}${label === "Human Approvals" && count ? `<span class="count" aria-label="${count} pending policy reviews">${count}</span>` : ""}</a>`).join("")}</details>`,
   )
   .join("")}
   <div class="tree-tools" role="group" aria-label="Project tools">
   <small>Project tools</small>
   ${["Ecosystem","Workbench","Capabilities"].map(name =>
     `<button data-action="${name}" ${name === marker ? 'aria-current="page"' : ""}>${icon(name)}${name}</button>`).join("")}
   </div></div>
 <small role="status"></small></div>`;
  const toggle = nav.querySelector(".tree-toggle"),
    input = nav.querySelector("input"),
    groups = [...nav.querySelectorAll("details")];
  toggle.onclick = () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    if (open) input.focus();
  };
  const selected = nav.querySelector("[aria-current]");
  if (selected) {
    const list = nav.querySelector(".tree-groups");
    const bottom =
      selected.getBoundingClientRect().bottom -
      list.getBoundingClientRect().bottom;
    if (bottom > 0) list.scrollTop = bottom + 8;
  }
  const restore = () => {
    input.value = "";
    input.oninput();
  };
  input.oninput = () => {
    const term = input.value.trim().toLowerCase();
    let total = 0;
    for (const group of groups) {
      let hits = 0;
      const matches = group
        .querySelector("summary")
        .textContent.toLowerCase()
        .includes(term);
      for (const a of group.querySelectorAll("a")) {
        a.hidden = !matches && !a.textContent.toLowerCase().includes(term);
        if (!a.hidden) hits++;
      }
      total += hits;
      group.hidden = !hits;
      group.open = term
        ? !!hits
        : group.querySelector("[aria-current]") !== null;
    }
    const tools = nav.querySelector(".tree-tools");
    let visible = 0;
    for (const button of tools.querySelectorAll("button")) {
      button.hidden = !button.textContent.toLowerCase().includes(term);
      if (!button.hidden) visible++;
    }
    tools.hidden = !visible;
    total += visible;
    nav.querySelector("[role=status]").textContent = term
      ? total
        ? total + " matches"
        : "No pages found"
      : "";
  };
  nav.onkeydown = (e) => {
    if (e.key === "Escape") {
      if (input.value) {
        restore();
        input.focus();
      } else if (toggle.getAttribute("aria-expanded") === "true") {
        toggle.click();
        toggle.focus();
      }
    } else if (e.key === "Enter" && e.target === input) {
      nav.querySelector("a:not([hidden]), .tree-tools button:not([hidden])")?.click();
    }
  };
  nav.onclick = (e) => {
    if (e.target.closest("[data-action]")) {
      toggle.setAttribute("aria-expanded", "false");
      if (input.value) restore();
    }
  };
}
