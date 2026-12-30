const el = id => document.getElementById(id);
const stages = ["Request", "Offers", "Selection", "Draft"];
const number = value => value.toLocaleString("en-US");
const money = value => "$" + number(value);
const runs = new Map();
const drafts = new Map();
let key = "";
let current;
let index;
let pending;

function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  el("theme").textContent = dark ? "Light mode" : "Dark mode";
}
theme(matchMedia("(prefers-color-scheme: dark)").matches);
el("theme").onclick = () => theme(!document.documentElement.classList.contains("dark"));

function node(tag, text) {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
}

function facts(values) {
  return Object.entries(values).flatMap(([label, value]) => [node("dt", label), node("dd", value)]);
}

function renderState({ stage, state }) {
  el("heading").textContent = stages[index] + " state";
  const details = node("dl", "");
  details.append(...facts({ Budget: money(state.budget), "Max days": state.days }));
  el("state").replaceChildren(details);
  if (state.offers) {
    const table = node("table", "");
    const header = table.createTHead().insertRow();
    header.append(...["Supplier", "Price", "Days"].map(title => node("th", title)));
    const body = table.createTBody();
    for (const offer of state.offers) {
      body.insertRow().append(node("th", offer.supplier), node("td", money(offer.price)), node("td", offer.days));
    }
    el("state").append(table);
  }
  if (stage === "selection" || stage === "draft") {
    const decision = node("dl", "");
    decision.append(...facts({ Agent: state.agent, Selected: state.selected?.supplier ?? "No eligible offer" }));
    if (stage === "draft") {
      decision.append(...facts({
        Model: state.model, Draft: state.draft,
        "Prompt tokens": number(state.promptTokens), "Output tokens": number(state.completionTokens),
      }));
    }
    el("state").append(decision);
  }
}

function renderComparison({ baseline, candidate, delta, reusedStages }) {
  el("usage").textContent = `Compared with ${nameOf(current.parent)}. Reused ${reusedStages} of 4 checkpoints.`;
  el("metrics").replaceChildren();
  function metric(label, field, format = number) {
    const show = value => value === null ? "N/A" : format(value);
    const change = delta[field];
    let difference;
    if (change === undefined) difference = baseline[field] === candidate[field] ? "Same" : "Changed";
    else if (change === null) difference = "N/A";
    else difference = (change > 0 ? "+" : change < 0 ? "−" : "") + format(Math.abs(change));
    el("metrics").insertRow().append(node("th", label), node("td", show(baseline[field])),
      node("td", show(candidate[field])), node("td", difference));
  }
  metric("Supplier", "supplier", String);
  metric("Eligible", "eligible", value => value ? "Yes" : "No");
  metric("Price", "price", money);
  metric("Days", "days");
  metric("Total tokens", "tokens");
  metric("Total cost (nUSD)", "costNusd");
  metric("New tokens", "newTokens");
  metric("New cost (nUSD)", "newCostNusd");
}

function nameOf(id) {
  const position = [...runs.keys()].indexOf(id);
  return position === 0 ? "Original" : "Branch " + position;
}

function renderRun(run, comparison) {
  if (run.parent) {
    if (comparison.reusedStages !== run.fork + 1) throw Error();
    for (const metrics of [comparison.baseline, comparison.candidate]) {
      if (typeof metrics.eligible !== "boolean" ||
          !["tokens", "costNusd", "newTokens", "newCostNusd"].every(field => Number.isInteger(metrics[field]))) throw Error();
    }
    for (const metrics of [comparison.baseline, comparison.candidate, comparison.delta]) {
      if (!["price", "days", "tokens", "costNusd"].every(field =>
        metrics[field] === null || Number.isInteger(metrics[field]))) throw Error();
    }
  }
  runs.set(run.id, run);
  current = run;
  el("runs").replaceChildren(...[...runs.keys()].map(id => new Option(nameOf(id) + " · " + id.slice(0, 8), id)));
  el("runs").value = run.id;
  el("identity").replaceChildren(...facts({ ID: run.id, Parent: run.parent ?? "None", Digest: run.digest }));
  el("lineage").classList.toggle("review", !!run.parent);
  el("lineage").textContent = run.parent
    ? `From ${nameOf(run.parent)} after ${stages[run.fork]} · Review required`
    : "Immutable original · Historical review recorded";
  el("comparison").hidden = !run.parent;
  if (run.parent) renderComparison(comparison);
  el("timeline").replaceChildren(...stages.map((stage, i) => {
    const button = node("button", stage);
    button.dataset.step = i + 1;
    button.append(node("span", !run.parent ? "Recorded" : i <= run.fork ? "Reused" : "Simulated"));
    button.onclick = () => replay(i);
    return button;
  }));
  selectFrame(run.parent ? 3 : 1);
}

const draftKey = () => current.id + ":" + index;
function defaults() {
  const { budget, days } = current.frames[index].state;
  const { agent, model } = current.settings;
  return index === 2 ? { model } : { budget, days, agent, model };
}

function selectFrame(i) {
  index = i;
  [...el("timeline").children].forEach((button, step) => {
    if (step === i) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  renderState(current.frames[i]);
  const showResult = i === 3 && current.parent;
  el("branch").parentElement.hidden = !!showResult;
  (showResult ? document.querySelector(".split") : el("inspector")).append(el("comparison"));
  el("branch").hidden = i === 3;
  el("inputs").hidden = i >= 2;
  el("boundary").textContent = i === 3
    ? "Draft is final. Choose an earlier checkpoint to branch."
    : `Keep everything through ${stages[i]}. Change ${i === 2 ? "the model" : "at least one setting"} to simulate the remaining steps.`;
  el("feedback").textContent = "";
  const saved = drafts.get(draftKey());
  for (const [field, value] of Object.entries(defaults())) el(field).value = saved?.[field] ?? value;
  if (i >= 2) {
    // Hidden number inputs must not block model-only changes after an invalid draft.
    el("budget").value = current.settings.budget;
    el("days").value = current.settings.days;
  }
  if (runs.size >= 33 && i < 3) {
    el("branch").hidden = true;
    el("boundary").textContent = "This lab has reached its limit of 32 branches.";
  }
}

el("branch").oninput = () => {
  const draft = drafts.get(draftKey()) ?? {};
  for (const field of Object.keys(defaults())) draft[field] = el(field).value;
  drafts.set(draftKey(), draft);
  el("feedback").textContent = "";
};

function logout() {
  pending?.abort();
  pending = null;
  key = el("key").value = "";
  runs.clear();
  drafts.clear();
  current = null;
  el("branch").reset();
  for (const id of ["tenant", "state", "runs", "metrics", "timeline", "identity", "usage", "lineage", "notice", "access", "feedback"]) {
    el(id).replaceChildren();
  }
  el("workspace").hidden = el("logout").hidden = el("inspector").hidden = true;
  el("login").hidden = false;
  document.querySelectorAll("main button, input, select").forEach(control => control.disabled = false);
  el("key").focus();
}
el("logout").onclick = logout;
window.addEventListener("pagehide", logout);

// Serialize actions. A response from a prior sign-in never updates a new session.
async function request(path, payload, status, progress, apply) {
  if (pending) return;
  const task = new AbortController();
  pending = task;
  const previous = document.activeElement;
  const controls = document.querySelectorAll("main button, input, select");
  controls.forEach(control => control.disabled = true);
  status.classList.remove("error");
  status.textContent = progress;
  const timeout = setTimeout(() => task.abort(), 15000);
  try {
    const response = await fetch("/api/" + path, {
      method: "POST", mode: "same-origin", redirect: "error", cache: "no-store", credentials: "omit",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + key },
      signal: task.signal, body: JSON.stringify(payload),
    });
    if (!response.ok) throw response.status;
    const data = await response.json();
    if (pending !== task) return;
    status.textContent = "";
    controls.forEach(control => control.disabled = false);
    apply(data);
    if (document.activeElement === document.body) previous.focus();
  } catch (error) {
    if (pending !== task) return;
    controls.forEach(control => control.disabled = false);
    if (error === 403 || status === el("access")) {
      logout();
      status = el("access");
    }
    status.classList.add("error");
    status.textContent = error === 403 ? "Access denied. Check your session key and sign in again."
      : status === el("access") ? "Cannot reach the lab. Check the server and sign in again."
      : error === 409 ? "History is stale or the request conflicts. Refresh history and check the branch limit."
      : error === 400 ? "The lab rejected this request. Check the settings and try again."
      : path === "branch" ? "Branch result unknown. Retry with the same settings to recover it."
      : "Could not load saved evidence. Check the lab and retry.";
    if (status !== el("access")) status.focus();
  } finally {
    clearTimeout(timeout);
    if (pending === task) pending = null;
  }
}

function checkRun(run) {
  if (!run.id || !run.digest || !run.settings || run.frames.length !== 4 ||
      !stages.every((stage, i) => run.frames[i].stage === stage.toLowerCase() && run.frames[i].state) ||
      (run.parent ? run.review !== "required" : run.review !== "recorded")) throw Error();
  for (const [i, { state }] of run.frames.entries()) {
    if (!Number.isInteger(state.budget) || !Number.isInteger(state.days) ||
        (i > 0 && (!Array.isArray(state.offers) || state.offers.length !== 3 ||
          state.offers.some(offer => !Number.isInteger(offer.price) || !Number.isInteger(offer.days)))) ||
        (i > 1 && (!state.agent || !("selected" in state))) ||
        (i === 3 && (!state.draft || !Number.isInteger(state.promptTokens) || !Number.isInteger(state.completionTokens)))) {
      throw Error();
    }
  }
}

function snapshot() {
  const entering = el("workspace").hidden;
  request("snapshot", {}, entering ? el("access") : el("notice"), "Loading history…", ({ tenant, runs: history }) => {
    if (!["red", "blue"].includes(tenant) || !Array.isArray(history) || history.length > 33) throw Error();
    const seen = new Set();
    for (const run of history) {
      checkRun(run);
      if (seen.has(run.id) || (seen.size ? !seen.has(run.parent) : run.parent !== null)) throw Error();
      seen.add(run.id);
    }
    runs.clear();
    history.forEach(run => runs.set(run.id, run));
    el("tenant").textContent = "Tenant · " + tenant;
    el("workspace").hidden = el("logout").hidden = false;
    el("login").hidden = true;
    el("inspector").hidden = el("runs").hidden = !history.length;
    if (history.length) {
      renderRun(history[0]);
      el("runs").focus();
    } else {
      el("notice").textContent = "No recorded runs. Complete the synthetic workflow and refresh history.";
      el("refresh").focus();
    }
  });
}
el("login").onsubmit = event => {
  event.preventDefault();
  key = el("key").value.trim();
  el("key").value = "";
  snapshot();
};
el("key").disabled = false;
el("refresh").onclick = snapshot;

function openRun(id) {
  const run = runs.get(id);
  el("notice").textContent = "";
  if (!run.parent) {
    renderRun(run);
    el("runs").focus();
    return;
  }
  el("runs").value = current.id;
  request("compare", { left: run.parent, right: id }, el("notice"), "Comparing with parent…", comparison => {
    renderRun(run, comparison);
    el("runs").focus();
  });
}
el("runs").onchange = () => openRun(el("runs").value);
el("parent").onclick = () => openRun(current.parent);

// PostgreSQL JSONB can reorder object keys. Array order and types still matter.
function sameEvidence(a, b) {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object" ||
      Array.isArray(a) !== Array.isArray(b)) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length &&
    keys.every(key => Object.hasOwn(b, key) && sameEvidence(a[key], b[key]));
}

function replay(i) {
  request("replay", { id: current.id, index: i }, el("notice"), "Reading saved state…", ({ frame }) => {
    if (!sameEvidence(frame, current.frames[i])) throw 409;
    selectFrame(i);
    el("notice").textContent = `${stages[i]} replayed from saved evidence.`;
    el("timeline").children[i].focus();
  });
}
el("replay").onclick = () => replay(index);

el("branch").onsubmit = event => {
  event.preventDefault();
  const changes = {};
  for (const [field, value] of Object.entries(defaults())) {
    const input = el(field);
    const next = input.type === "number" ? input.valueAsNumber : input.value;
    if (next !== value) changes[field] = next;
  }
  const status = el("feedback");
  if (!Object.keys(changes).length) {
    status.classList.add("error");
    status.textContent = "Change a setting before creating a branch.";
    status.focus();
    return;
  }
  const draft = drafts.get(draftKey()) ?? {};
  const signature = JSON.stringify(changes);
  if (draft.signature !== signature) {
    draft.signature = signature;
    draft.requestId = crypto.randomUUID();
    drafts.set(draftKey(), draft);
  }
  const { id, digest } = current;
  request("branch", { id, digest, index, changes, requestId: draft.requestId }, status, "Creating branch…", ({ run, comparison }) => {
    checkRun(run);
    if (run.parent !== id || run.fork !== index || run.id === id) throw Error();
    const source = draftKey();
    renderRun(run, comparison);
    drafts.delete(source);
    el("notice").textContent = "Branch saved. The parent is unchanged.";
    el("result").focus();
  });
};
