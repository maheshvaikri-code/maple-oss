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

function deployment(item) {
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
  row.append(info, release, count, details);
  return row;
}

export function mountProduction(host, request) {
  host.classList.add("panel", "production");
  host.innerHTML = `
    <div class="head">
      <div><h2>Production readiness</h2>
        <p>Only active releases accept new runs. Workers process queued runs.</p>
      </div>
      <button type="button">Refresh readiness</button>
    </div>
    <p role="status"></p>
    <div class="production-list"></div>`;
  const button = host.querySelector("button");
  const status = host.querySelector('[role="status"]');
  const list = host.querySelector(".production-list");
  let checked;
  async function refresh() {
    if (button.hasAttribute("aria-disabled")) return;
    button.setAttribute("aria-disabled", "true");
    status.textContent = "Checking release status and worker availability…";
    try {
      const result = await request({ op: "readiness" });
      if (!host.isConnected) return;
      const rows = result.deployments.map(deployment);
      list.replaceChildren(...rows);
      checked = new Date().toLocaleTimeString();
      status.textContent = rows.length
        ? "Checked at " + checked + " · PostgreSQL runtime"
        : "No registered production workflows in this project.";
      button.textContent = "Refresh readiness";
    } catch {
      if (!host.isConnected) return;
      status.textContent = checked
        ? "Readiness is out of date. Last checked at " + checked + ". Retry to check again."
        : "Could not check readiness. Check the runtime connection and retry.";
      button.textContent = "Retry";
    } finally {
      button.removeAttribute("aria-disabled");
    }
  }
  button.onclick = refresh;
  refresh();
}
