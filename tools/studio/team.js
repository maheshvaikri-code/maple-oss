(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const fields = ["count", "p95Ms", "promptTokens", "completionTokens", "costNusd"];
  let key = "";
  let request, revision;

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
    el("tokens").disabled = el("cost").disabled = el("save").disabled =
    el("key").disabled = el("login").disabled = el("refresh").disabled = pending;
  }

  function logout() {
    request?.abort();
    request = undefined;
    key = el("key").value = "";
    for (const id of [...fields, "tenant", "events", "coverage"]) el(id).replaceChildren();
    revision = undefined;
    el("policy").hidden = el("limits").hidden = true;
    el("tokens").value = el("cost").value = "";
    for (const id of ["usage", "policyRevision", "costDetails"]) el(id).replaceChildren();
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

  function limits(policy, writable) {
    revision = policy.revision;
    el("policyRevision").textContent = "Policy revision " + revision +
      " · Lifetime lexical tokens · " + (writable ? "Budget administrator" : "Read only");
    el("usage").replaceChildren();
    for (const name of ["router", "researcher", "evaluator"]) {
      const box = document.createElement("div");
      const title = document.createElement("dt");
      title.textContent = name[0].toUpperCase() + name.slice(1);
      const value = document.createElement("dd");
      value.textContent = policy.used[name].toLocaleString() + " / " + policy.tokens.toLocaleString();
      box.append(title, value);
      el("usage").append(box);
    }
    el("costDetails").textContent = "Estimated spend · " + policy.spentNusd.toLocaleString() +
      " of " + policy.costNusd.toLocaleString() + " nanoUSD at 100 nanoUSD per token (synthetic). " +
      "Failed grounding checks · " + policy.failed;
    el("tokens").value = policy.tokens;
    el("cost").value = policy.costNusd;
    el("policy").hidden = false;
    el("limits").hidden = !writable;
  }

  function render({tenant, events, summary, policy, writable}) {
    if (policy) limits(policy, writable);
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

  async function refresh(change) {
    if (request) return;
    const controller = new AbortController();
    request = controller;
    const signingIn = !el("signin").hidden;
    busy(true);
    notice(change ? "Saving limits…" : signingIn ? "Signing in…" : "Refreshing…");
    try {
      const response = await fetch(change ? "/api/budget" : "/api/snapshot", {
        method: "POST", credentials: "omit", cache: "no-store", redirect: "error",
        headers: {Authorization: "Bearer " + key, "Content-Type": "application/json"},
        body: JSON.stringify(change ?? {}), signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)])
      });
      if (!response.ok) throw response;
      const data = await response.json();
      controller.signal.throwIfAborted();
      render(data);
      session(true);
      notice((change ? "Limits saved at " : "Updated at ") + new Date().toLocaleTimeString());
    } catch (error) {
      if (controller.signal.aborted) return;
      if ([401, 403].includes(error.status)) {
        logout();
        notice("Key not recognized. Check your Studio key and sign in again.", true);
      } else if (change) {
        revision = undefined;
        notice(error.status === 409 ? "The limits changed or a run is active. Refresh before editing again."
          : "Save unconfirmed. Refresh to check current limits.", true);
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
        el("save").disabled = !revision;
        if (document.activeElement === document.body) {
          el(el("signin").hidden ? "refresh" : "key").focus();
        }
      }
    }
  }

  el("limits").onsubmit = event => {
    event.preventDefault();
    if (!request && revision) void refresh({revision, tokens: el("tokens").valueAsNumber,
      costNusd: el("cost").valueAsNumber});
  };
  el("signin").onsubmit = event => {
    event.preventDefault();
    if (request) return;
    key = el("key").value.trim();
    el("key").value = "";
    void refresh();
  };
  el("refresh").onclick = () => void refresh();
  el("logout").onclick = logout;
  window.addEventListener("pagehide", logout);
})();
