// This manifest lives only in the current view. No selection reaches the host.
function node(tag, text = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}

function entries(report) {
  const items = [
    ...report.skills.map(item => ({ ...item, kind: "Skill", source: "Tool registry" })),
    ...report.hooks.map(name => ({ name, kind: "Hook", source: "Host declaration" })),
    ...report.plugins.map(item => ({ ...item, kind: "Plugin", source: "Connector catalog" })),
  ];
  for (const item of items) {
    item.policy = report.policies?.find(policy =>
      policy.kind === item.kind.toLowerCase() && policy.name === item.name &&
      policy.version === (item.version ?? null));
  }
  return items;
}

function policyIssues(item) {
  const policy = item.policy;
  if (policy?.conflict) return ["conflicting host declarations"];
  const issues = [];
  if (!policy?.owner) issues.push("owner missing");
  if (!Array.isArray(policy?.permissions)) issues.push("permissions missing");
  if (item.kind === "Plugin" && policy?.approved !== true)
    issues.push(policy?.approved === false ? "release not approved" : "release pin missing");
  return issues;
}

function readiness(items) {
  if (!items.length) return "Select extensions to check the manifest.";
  const plugins = items.filter(item => item.kind === "Plugin");
  if (new Set(plugins.map(item => item.name)).size !== plugins.length)
    return "Choose one version per plugin.";
  const blocked = items.find(item => policyIssues(item).length);
  if (blocked)
    return blocked.title + " · " + policyIssues(blocked).join(", ") + ". Check with the host.";
  if (items.some(item => item.approval) && !items.some(item => item.kind === "Hook" && item.name === "before_tool"))
    return "Add before_tool for approval checks. Ask the host if the hook is missing.";
  return "";
}

export function mountExtensions(el, request) {
  const panel = node("section", "", "panel");
  const head = node("div", "", "head");
  const intro = node("div");
  intro.append(node("h2", "Extension manifest"),
    node("p", "Selections stay in this view. Nothing is activated."));
  const refresh = node("button", "Refresh extensions");
  refresh.type = "button";
  head.append(intro, refresh);
  const controls = node("div", "", "pad");
  const label = node("label", "Find extensions");
  const query = node("input");
  query.type = "search";
  query.maxLength = 128;
  label.append(query);
  const status = node("p");
  const manifest = node("div");
  for (const live of [status, manifest]) live.setAttribute("role", "status");
  controls.append(label, status, manifest);
  const rows = node("div");
  panel.append(head, controls, rows);
  el.append(panel);
  const selected = new Set();
  const identity = item => item.kind + " " + item.title;

  function render(report) {
    const items = entries(report);
    for (const item of items) item.title = [item.name, item.version].filter(Boolean).join(" ");
    function update() {
      const picked = items.filter(item => selected.has(identity(item)));
      const issue = readiness(picked);
      manifest.replaceChildren(node("b", issue || "Ready for review. The host must verify access and credentials.",
        !picked.length ? "" : issue ? "signal-amber" : "signal-good"));
      if (picked.length) manifest.append(node("p", picked.map(identity).join(" · ")));
    }
    function row(item) {
      const line = node("div", "", "bench-line");
      const description = node("div");
      description.append(node("b", item.title), node("small", item.kind));
      const issues = policyIssues(item);
      if (issues.length) description.append(node("small", issues.join(" · "), "signal-amber"));
      const details = node("details");
      const summary = node("summary", "Inspect");
      summary.setAttribute("aria-label", "Inspect " + item.title);
      details.append(summary, node("small", item.source));
      const policy = item.policy;
      if (!policy?.conflict) {
        details.append(node("small", "Owner · " + (policy?.owner ?? "Unknown")),
          node("small", "Declared permissions · " +
            (policy?.permissions ? policy.permissions.join(", ") || "None" : "Unknown")));
      }
      if (item.kind === "Plugin") {
        const pins = items.filter(other => other.kind === "Plugin" &&
          other.name === item.name && other.policy?.approved === true);
        details.append(node("small", "Approved releases in view · " +
          (pins.map(other => other.version).join(", ") || "None listed")));
      }
      if (item.kind !== "Hook")
        details.append(node("small", item.approval ? "Approval required" : "No approval required"));
      if (item.kind === "Plugin")
        details.append(node("small", item.credential ? "Credential required" : "No credential required"));
      const button = node("button");
      button.type = "button";
      const key = identity(item);
      function sync() {
        button.textContent = selected.has(key) ? "Remove" : "Add";
        button.setAttribute("aria-label", button.textContent + " " + item.title);
      }
      button.onclick = () => {
        if (selected.has(key)) selected.delete(key);
        else selected.add(key);
        sync();
        update();
      };
      sync();
      line.append(description, details, button);
      return line;
    }
    const current = new Set(items.map(identity));
    for (const key of selected) if (!current.has(key)) selected.delete(key);
    query.oninput = () => {
      const term = query.value.trim().toLowerCase();
      const matches = items.filter(item => identity(item).toLowerCase().includes(term));
      status.textContent = (report.lab ? "Synthetic lab" : "Workspace registries") + " · " +
        (!items.length ? "No extensions listed." : matches.length ?
          matches.length + " of " + items.length + " extensions" : "No matching extensions.") +
        (report.truncated ? " Only displayed entries are searchable." : "");
      rows.replaceChildren(...matches.map(row));
    };
    query.disabled = !items.length;
    query.oninput();
    if (items.length) update();
  }

  async function load() {
    if (refresh.getAttribute("aria-disabled") === "true") return;
    refresh.setAttribute("aria-disabled", "true");
    query.disabled = true;
    query.oninput = null;
    rows.replaceChildren();
    manifest.replaceChildren();
    status.textContent = "Reading extension registries…";
    try {
      const report = await request();
      if (!panel.isConnected) return;
      refresh.textContent = "Refresh extensions";
      if (report === null) {
        selected.clear();
        status.textContent = "No extension registries configured. Ask the workspace host to bind them.";
      } else render(report);
    } catch {
      status.textContent = "Extensions unavailable. Check workspace access and retry.";
      refresh.textContent = "Retry extensions";
    } finally {
      refresh.removeAttribute("aria-disabled");
    }
  }
  refresh.onclick = load;
  load();
}
