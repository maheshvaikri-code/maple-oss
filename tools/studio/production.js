import { stateChip } from "./states.js";

const actions = new Map([
  ["propose", "Proposed"],
  ["approve", "Approved"],
  ["pause", "Paused"],
  ["reject", "Rejected"],
]);

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

const metrics = [
  ["queued", "Queued"], ["oldest_seconds", "Oldest queue age"],
  ["running", "Running"], ["waiting", "Awaiting approval"],
  ["expired", "Expired leases"], ["uncertain", "Reconcile"],
  ["failed", "Failed"], ["completed", "Completed"],
];
const guidance = new Map([
  ["HEALTH_UNKNOWN", "Run counts unavailable. Check the runtime version."],
  ["NO_LIVE_WORKER", "Check worker registration before activation."],
  ["LEASE_EXPIRED", "Inspect expired leases before recovery."],
  ["RECONCILIATION_REQUIRED", "Verify external outcomes before retrying any effects."],
  ["RUN_FAILED", "Inspect the failed runs in the runtime ledger."],
  ["APPROVAL_WAITING", "Review pending run approvals."],
  ["QUEUE_STALLED", "The oldest run has waited at least five minutes. Check worker capacity."],
]);
const decisions = {
  propose: ["Propose release", "This replaces any pending proposal for this workflow. An independent approver must activate it."],
  approve: ["Approve release", "New runs will use this version. Any previous active version will stop accepting new runs."],
  reject: ["Reject release", "This clears the pending proposal. The active version stays unchanged."],
  pause: ["Pause release", "New runs will stop. Existing runs can still finish."],
};

function deployment(item, role, review) {
  const { capability, active, pending, ready, revision, workers, fingerprint, recent } = item;
  if (
    !capability || typeof capability !== "string" ||
    !fingerprint || typeof fingerprint !== "string" ||
    ![active, pending, ready].every(value => typeof value === "boolean") ||
    ![workers, revision].every(value => Number.isSafeInteger(value) && value >= 0) ||
    !Array.isArray(recent)
  ) throw Error("Incomplete deployment");

  const row = document.createElement("article");
  row.className = "pad";
  const info = document.createElement("div");
  info.append(element("h3", capability), element("p", "Release revision " + revision));
  const release = active
    ? stateChip("enabled", "Active")
    : pending
      ? stateChip("pending", "Pending approval")
      : stateChip("disabled", "Inactive");
  const count = element("span", workers + (workers === 1 ? " live worker" : " live workers"));
  if (!ready) count.className = "signal-amber";
  const details = document.createElement("details");
  details.append(
    element("summary", "Fingerprint and recent changes"),
    element("code", fingerprint),
  );
  const events = document.createElement("ol");
  for (const event of recent) {
    const date = new Date(event.at);
    if (!actions.has(event.action) || !Number.isSafeInteger(event.revision) || !Number.isFinite(date.valueOf()))
      throw Error("Incomplete release history");
    events.append(element("li", actions.get(event.action) + " · Revision " + event.revision + " · " + date.toLocaleString()));
  }
  details.append(recent.length ? events : element("p", "No release changes recorded."));
  row.append(info, release, count);
  if (item.health) {
    const counts = document.createElement("dl");
    for (const [key, label] of metrics) {
      const value = item.health[key];
      if (!Number.isSafeInteger(value) || value < 0) throw Error("Invalid health");
      const pair = document.createElement("div");
      pair.append(element("dt", label), element("dd", key === "oldest_seconds" ? value + " s" : value));
      counts.append(pair);
    }
    row.append(counts);
  }
  for (const code of item.alerts ?? []) {
    const alert = element("p", guidance.get(code) ?? "Check runtime health.");
    alert.className = "production-alert";
    row.append(alert);
  }
  row.append(details);
  const choices = role === "operator"
    ? active ? ["pause"] : pending ? [] : ["propose"]
    : role === "approver" && pending ? ["reject", "approve"] : [];
  if (choices.length) {
    const group = document.createElement("div");
    group.className = "actions";
    for (const op of choices) {
      const action = element("button", decisions[op][0]);
      action.type = "button";
      if (op === "approve" && !ready) action.disabled = true;
      if (op === "approve" || op === "propose") action.className = "primary";
      action.onclick = () => review(op, item);
      group.append(action);
    }
    row.append(group);
  }
  return row;
}

export function mountProduction(host, request, scope = {}) {
  host.classList.add("panel", "production");
  host.innerHTML = `
    <div class="head">
      <div><h2>Production readiness</h2>
        <p>Only active releases accept new runs. Workers process queued runs.</p>
      </div>
      <button type="button">Refresh readiness</button>
    </div>
    <p role="status"></p>
    <div class="production-list"></div>
    <dialog aria-labelledby="release-title">
      <h2 id="release-title"></h2><p></p><p></p>
      <small>Release fingerprint</small><code></code>
      <div class="actions"><button type="button">Cancel</button>
        <button type="button" class="primary"></button></div>
    </dialog>`;
  const button = host.querySelector("button");
  const status = host.querySelector('[role="status"]');
  const list = host.querySelector(".production-list");
  const dialog = host.querySelector("dialog");
  const [cancel, confirm] = dialog.querySelectorAll("button");
  cancel.onclick = () => dialog.close();
  let checked;
  function review(op, { capability, fingerprint, revision }) {
    if (list.inert) return;
    const [title, impact] = decisions[op];
    dialog.querySelector("h2").textContent = title + "?";
    const [target, explanation] = dialog.querySelectorAll("p");
    target.textContent = [scope.tenant, scope.workspace, capability, "Revision " + revision].join(" / ");
    explanation.textContent = impact;
    dialog.querySelector("code").textContent = fingerprint;
    confirm.textContent = title;
    confirm.onclick = () => {
      if (!dialog.open || list.inert) return;
      dialog.close();
      button.focus();
      refresh({ op, capability, fingerprint, revision, confirm: true });
    };
    dialog.showModal();
    cancel.focus();
  }

  async function refresh(change) {
    if (button.hasAttribute("aria-disabled")) return;
    button.setAttribute("aria-disabled", "true");
    list.inert = true;
    let outcome = "";
    try {
      if (change) {
        status.textContent = "Recording release decision…";
        const receipt = await request(change);
        if (receipt.action !== change.op || receipt.revision !== change.revision + 1)
          throw Error("Unconfirmed decision");
        outcome = actions.get(change.op) + " " + change.capability + " · Revision " + receipt.revision + ". ";
      }
      status.textContent = outcome + "Checking release status and worker availability…";
      const result = await request({ op: "readiness" });
      if (!host.isConnected) return;
      const rows = result.deployments.map(item => deployment(item, scope.role, review));
      list.replaceChildren(...rows);
      list.inert = false;
      checked = new Date().toLocaleTimeString();
      status.textContent = rows.length
        ? outcome + "Checked at " + checked + " · PostgreSQL runtime"
        : "No registered production workflows in this project.";
      button.textContent = "Refresh readiness";
    } catch (error) {
      if (!host.isConnected) return;
      for (const action of list.querySelectorAll("button")) action.disabled = true;
      list.inert = false;
      status.textContent = change && !outcome
        ? error.message === "409" ? "Release state changed or unavailable. Refresh readiness before deciding again."
          : "Decision unconfirmed. Refresh readiness and check the release history before trying again."
        : checked
        ? outcome + "Readiness is out of date. Last checked at " + checked + ". Retry to check again."
        : "Could not check readiness. Check the runtime connection and retry.";
      button.textContent = "Retry";
    } finally {
      button.removeAttribute("aria-disabled");
    }
  }
  button.onclick = () => refresh();
  refresh();
}
