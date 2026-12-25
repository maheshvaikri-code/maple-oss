const byId = (id) => document.getElementById(id);
const token = byId("token");
const hours = byId("hours");
const report = byId("report");
const status = byId("status");
const refresh = byId("refresh");
const expired = "Session expired. Request a fresh token to reconnect.";
let bearer = "";
let pending;
let deadline = Infinity;
let monotonicDeadline = Infinity;
let timer;

function node(tag, text) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  return element;
}

function utc(ms) {
  return new Date(ms).toISOString().replace("T", " ").slice(0, 19);
}

// Keep the ledger's decimal strings intact, including amounts beyond 2^53.
function dollars(value) {
  const digits = value.padStart(10, "0");
  return "$" + digits.slice(0, -9) + "." + digits.slice(-9);
}

function table(headers, rows) {
  const grid = node("table");
  const heading = grid.createTHead().insertRow();
  for (const title of headers) {
    const cell = node("th", title);
    cell.scope = "col";
    heading.append(cell);
  }
  const body = grid.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    values.forEach((value, index) => {
      const cell = row.insertCell();
      cell.dataset.label = headers[index];
      cell.textContent = value ?? "Unavailable";
    });
  }
  return grid;
}

function comparison({ current, previous, alerts, kind }) {
  const panel = node("div");
  panel.setAttribute("aria-live", "polite");
  if (alerts.length) {
    const list = node("ul");
    for (const alert of alerts) list.append(node("li", alert.replaceAll("_", " ")));
    panel.append(node("h2", "Alerts"), list);
  } else {
    panel.append(node("p", "No alerts for this group."));
  }

  const cards = node("dl");
  function metric(label, key, format = String) {
    const value = (data) => (data[key] == null ? "Unavailable" : format(data[key]));
    const card = node("div");
    card.append(
      node("dt", label),
      node("dd", value(current)),
      node("dd", "Prior · " + value(previous)),
    );
    cards.append(card);
  }
  metric("Events", "count");
  metric("Errors", "errors");
  metric("Quality", "quality_bp", (bp) => (bp / 100).toFixed(2) + "%");
  metric("P95 latency", "p95_ms", (ms) => ms + " ms");
  if (kind === "model") metric("Cost", "cost_nusd", dollars);
  panel.append(cards);

  const fields = [
    ["Scored events", "scored"],
    ["Timed events", "timed"],
  ];
  if (kind === "model") {
    fields.push(
      ["Known usage", "usage_known"],
      ["Unpriced events", "unpriced"],
      ["Prompt tokens", "prompt_tokens"],
      ["Completion tokens", "completion_tokens"],
      ["Cost (nUSD)", "cost_nusd"],
    );
  }
  panel.append(
    table(
      ["Coverage", "Current", "Prior"],
      fields.map(([label, key]) => [label, current[key], previous[key]]),
    ),
  );
  return panel;
}

function show(data, selected) {
  const { tenant, end_ms, window_ms, groups, recent } = data;
  const summary = node("section");
  summary.append(
    node("small", "Tenant scorecards"),
    node("h1", tenant),
    node("p", "Current · " + utc(end_ms - window_ms) + " – " + utc(end_ms) + " UTC"),
    node(
      "p",
      "Prior · " + utc(end_ms - 2 * window_ms) + " – " + utc(end_ms - window_ms) + " UTC",
    ),
  );
  if (groups.length) {
    const row = node("div");
    row.className = "row";
    const label = node("label", "Group");
    label.htmlFor = "group";
    const select = node("select");
    select.id = "group";
    for (const group of groups) {
      const count = group.alerts.length;
      const title = group.kind + " · " + (group.name || "(unnamed)");
      const option = new Option(
        title + (count ? " · alerts (" + count + ")" : ""),
        JSON.stringify([group.kind, group.name]),
      );
      option.selected = option.value === selected;
      select.add(option);
    }
    const details = node("div");
    const update = () => details.replaceChildren(comparison(groups[select.selectedIndex]));
    select.addEventListener("change", update);
    update();
    row.append(label, select);
    summary.append(row, details);
  } else {
    summary.append(node("p", "No scorecard groups in either window. Try a longer window."));
  }

  const audit = node("section");
  audit.append(node("h2", "Recent events"), node("p", "Across all groups · up to 50 events"));
  if (recent.length) {
    const events = table(
      ["Time (UTC)", "Producer", "Agent", "Kind", "Status", "Trace ID"],
      recent.map((event) => [
        utc(event.timestamp_ms),
        event.producer,
        event.agent || "—",
        event.kind,
        event.status,
        event.trace_id,
      ]),
    );
    events.className = "events";
    audit.append(events);
  } else {
    audit.append(node("p", "No recent events."));
  }
  report.replaceChildren(summary, audit);
}

function closeSession(message, error = false) {
  pending?.abort();
  pending = undefined;
  clearTimeout(timer);
  deadline = Infinity;
  monotonicDeadline = Infinity;
  bearer = "";
  token.value = "";
  report.replaceChildren();
  hours.disabled = false;
  byId("controls").hidden = true;
  byId("access").hidden = false;
  status.toggleAttribute("data-error", error);
  status.textContent = message;
  if (message) token.focus();
}

function checkExpiry() {
  clearTimeout(timer);
  if (!bearer || deadline === Infinity) return;
  const remaining = Math.min(deadline - Date.now(), monotonicDeadline - performance.now());
  if (remaining <= 0) closeSession(expired, true);
  else timer = setTimeout(checkExpiry, Math.min(remaining, 2147483647));
}

async function load() {
  checkExpiry();
  if (!bearer || pending) return;
  const selected = byId("group")?.value;
  report.replaceChildren();
  refresh.disabled = hours.disabled = true;
  status.removeAttribute("data-error");
  status.textContent = "Loading scorecards…";
  const request = new AbortController();
  pending = request;
  const timeout = setTimeout(() => request.abort(), 15000);
  const started = Date.now();
  const monotonicStart = performance.now();
  try {
    const response = await fetch("/api/score", {
      method: "POST",
      headers: { Authorization: "Bearer " + bearer, "Content-Type": "application/json" },
      body: JSON.stringify({ hours: Number(hours.value) }),
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      signal: request.signal,
    });
    if (pending !== request) return;
    if (!response.ok) {
      const reason =
        response.status === 400
          ? "The comparison is unavailable. Choose a shorter window and reconnect."
          : response.status === 401 || response.status === 403
            ? "Access denied. Check your session token and try again."
            : "Console unavailable. Try again later.";
      closeSession(reason, true);
      return;
    }
    const data = await response.json();
    if (pending !== request) return;
    if (
      !Number.isSafeInteger(data.expires_in_ms) ||
      !Array.isArray(data.groups) ||
      !Array.isArray(data.recent) ||
      data.recent.length > 50 ||
      data.window_ms !== Number(hours.value) * 3600000
    ) {
      throw new Error("Invalid scorecard");
    }
    // Refresh may shorten the session, but can never extend it.
    deadline = Math.min(deadline, started + data.expires_in_ms);
    monotonicDeadline = Math.min(monotonicDeadline, monotonicStart + data.expires_in_ms);
    checkExpiry();
    if (pending !== request) return;
    show(data, selected);
    status.textContent = "Session expires by " + utc(deadline) + " UTC.";
    refresh.disabled = hours.disabled = false;
  } catch {
    if (pending === request) {
      closeSession("Could not load scorecards. Check the local console and reconnect.", true);
    }
  } finally {
    clearTimeout(timeout);
    if (pending === request) pending = undefined;
  }
}

byId("login").addEventListener("submit", (event) => {
  event.preventDefault();
  if (bearer) return;
  bearer = token.value.trim();
  token.value = "";
  if (!/^[a-f0-9]{64}$/i.test(bearer)) {
    closeSession("Enter a 64-character hexadecimal session token.", true);
    return;
  }
  byId("access").hidden = true;
  byId("controls").hidden = false;
  byId("close").focus();
  void load();
});
refresh.addEventListener("click", load);
hours.addEventListener("change", load);
byId("close").addEventListener("click", () => closeSession("Session closed."));
window.addEventListener("pagehide", () => closeSession(""));
document.addEventListener("visibilitychange", checkExpiry);
