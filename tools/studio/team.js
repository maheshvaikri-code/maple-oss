(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const fields = ["count", "p95Ms", "promptTokens", "completionTokens", "costNusd"];
  let key = "";
  let request;

  function theme(dark) {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    el("theme").textContent = dark ? "Light mode" : "Dark mode";
  }
  theme(matchMedia("(prefers-color-scheme: dark)").matches);
  el("theme").onclick = () => theme(document.documentElement.dataset.theme !== "dark");

  function notice(message, error = false) {
    el("notice").textContent = message;
    el("notice").classList.toggle("error", error);
  }

  function session(signedIn) {
    el("signin").hidden = signedIn;
    el("refresh").hidden = el("logout").hidden = el("report").hidden = !signedIn;
  }

  function busy(pending) {
    el("key").disabled = el("login").disabled = el("refresh").disabled = pending;
  }

  function logout() {
    request?.abort();
    request = undefined;
    key = el("key").value = "";
    for (const id of [...fields, "tenant", "events", "coverage"]) el(id).replaceChildren();
    session(false);
    busy(false);
    notice("");
    el("key").focus();
  }

  function format(field, value) {
    if (value === null) return "Unknown";
    if (!Number.isFinite(value) || value < 0) throw new Error("Invalid metric");
    if (field === "costNusd") return (value / 1e9).toLocaleString(undefined,
      {minimumFractionDigits: 2, maximumFractionDigits: 9});
    return value.toLocaleString() + (field === "p95Ms" ? " ms" : "");
  }

  function render({tenant, events, summary}) {
    if (!["red", "blue"].includes(tenant) || !Array.isArray(events) ||
        events.length > 100 || summary.count !== events.length) throw new Error("Invalid snapshot");
    const values = fields.map(field => format(field, summary[field]));
    const rows = events.map(event => {
      const row = document.createElement("tr");
      for (const value of [event.seq, new Date(event.at).toLocaleString(), event.actor,
        event.action, event.revision, event.trace, format("p95Ms", event.latencyMs),
        event.model ? (event.modelId ?? "Unknown") : "No", format("promptTokens", event.promptTokens),
        format("completionTokens", event.completionTokens), format("costNusd", event.costNusd)]) {
        row.insertCell().textContent = value;
      }
      return row;
    });
    const calls = events.filter(event => event.model);
    const usage = calls.filter(event => event.promptTokens !== null && event.completionTokens !== null);
    const cost = calls.filter(event => event.costNusd !== null);
    el("coverage").textContent = calls.length
      ? "Model calls with token counts: " + usage.length + " of " + calls.length +
        " · With cost estimates: " + cost.length + " of " + calls.length
      : "No model calls in these events.";
    el("tenant").textContent = "Tenant · " + tenant;
    fields.forEach((field, index) => { el(field).textContent = values[index]; });
    el("events").replaceChildren(...rows);
    el("empty").hidden = rows.length > 0;
    el("log").hidden = !rows.length;
  }

  async function refresh() {
    if (request) return;
    const controller = new AbortController();
    request = controller;
    const signingIn = !el("signin").hidden;
    busy(true);
    notice(signingIn ? "Signing in…" : "Refreshing…");
    try {
      const response = await fetch("/api/snapshot", {
        method: "POST", credentials: "omit", cache: "no-store", redirect: "error",
        headers: {Authorization: "Bearer " + key, "Content-Type": "application/json"},
        body: "{}", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)])
      });
      if (!response.ok) throw response;
      const data = await response.json();
      controller.signal.throwIfAborted();
      render(data);
      session(true);
      notice("Updated at " + new Date().toLocaleTimeString());
    } catch (error) {
      if (controller.signal.aborted) return;
      if ([401, 403].includes(error.status)) {
        logout();
        notice("Key not recognized. Check your Studio key and sign in again.", true);
      } else if (signingIn) {
        key = "";
        notice("Unable to sign in. Check the launcher and try again.", true);
      } else {
        notice("Showing the previous snapshot. Refresh to retry.", true);
      }
    } finally {
      if (request === controller) {
        request = undefined;
        busy(false);
        if (document.activeElement === document.body) {
          el(el("signin").hidden ? "refresh" : "key").focus();
        }
      }
    }
  }

  el("signin").onsubmit = event => {
    event.preventDefault();
    if (request) return;
    key = el("key").value.trim();
    el("key").value = "";
    void refresh();
  };
  el("refresh").onclick = refresh;
  el("logout").onclick = logout;
  window.addEventListener("pagehide", logout);
})();
