import { mountDelivery } from "./graph-lifecycle.js";
import { mountProjects } from "./projects.js";
import { mountHarness } from "./harness.js";
import { mountFleet, mountPlayground } from "./agent-fleet.js";
import { mountEcosystem, mountAgentBuild } from "./ecosystem.js";
import { tone } from "./states.js";
import { mountWorkbench } from "./workbench.js";
import { mountProduction } from "./production.js";
import { capabilities, destination, navigation } from "./capabilities.js";
import { renderControl } from "./control.js";
import { renderDirectory, mountContext, mountAssurance } from "./directory.js";
import { renderOperations, resetOperations } from "./operations.js";
const $ = (selector) => document.querySelector(selector);
const icons = {
  Workbench: "M3 4h18v16H3z M3 10h18 M10 10v10 M6 7h1 M10 7h1",
  Capabilities: "M3 4h18v16H3z M3 9h18 M9 9v11 M13 13h4 M13 16h3",
  "Control Center": "M3 3h7v7H3z M14 3h7v7h-7z M6 10v5h12v-5 M12 15v6",
  Operations: "M2 12h5l3-8 4 16 3-8h5",
  Ecosystem: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 17h7 M17.5 14v7",
  Overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Agents: "M9 2h6v6H9z M2 16h6v6H2z M16 16h6v6h-6z M12 8v4 M5 16v-4h14v4",
  Workflows:
    "M3 3h7v7H3z M14 14h7v7h-7z M6.5 10v5a3 3 0 0 0 3 3H14 M14 6h6m-3-3 3 3-3 3",
  "Access policy": "M12 2 3 6v5q0 7 9 11 9-4 9-11V6z M8 12l3 3 5-6",
  "Review inbox": "M3 14 6 4h12l3 10v6H3z M3 14h5l2 3h4l2-3h5",
  Audit:
    "M6 4h12a2 2 0 0 1 2 2v15H4V6a2 2 0 0 1 2-2 M9 2h6v5H9z M8 12h8m-8 4h5",
  refresh: "M20 11a8 8 0 1 0-2 6 M20 4v7h-7",
  moon: "M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0 M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2",
  exit: "M10 4H3v16h7 M8 12h13m-5-5 5 5-5 5",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  close: "M5 5l14 14M5 19 19 5",
  agent:
    "M5 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2M12 3v4M9 12v2m6-2v2",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  plus: "M12 4v16M4 12h16",
};
const icon = (name) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  icons[name] +
  '"/></svg>';
const escape = (value) =>
  String(value).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const btn = (label, action, cls = "", symbol = "", focusKey = action) =>
  '<button type="button" class="' +
  cls +
  '" data-action="' +
  escape(action) +
  '" data-focus-key="' + escape(focusKey) +
  '">' +
  (symbol ? icon(symbol) : "") +
  escape(label) +
  "</button>";
const control = (title, detail = "") =>
  "<div><b>" +
  escape(title) +
  "</b><small>" +
  escape(detail) +
  "</small></div>";
const chip = (label, cls = "good") =>
  '<span class="chip ' +
  cls +
  '"><span class="dot"></span>' +
  escape(label) +
  "</span>";
const row = (...values) => '<div class="gridrow">' + values.join("") + "</div>";
const note = (text) => '<p class="pad">' + escape(text) + "</p>";
const panel = (title, subtitle, content, action = "") =>
  '<section class="panel"><div class="head"><div><h2>' +
  title +
  "</h2><p>" +
  subtitle +
  "</p></div>" +
  action +
  "</div>" +
  content +
  "</section>";
const actions = (...buttons) =>
  '<div class="actions">' + buttons.join("") + "</div>";
const clone = structuredClone;
const main = $("#main"),
  dialog = $("dialog"),
  status = $("#status");
const workflowDrafts = [];
let projectScope = "", projectsEnabled = false;
let session = "",
  data,
  view = "Overview",
  draft,
  review,
  operation,
  loading = false,
  lastRead = "",
  busy = false,
  stale = false;
const media = matchMedia("(prefers-color-scheme: dark)");
function theme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  for (const toggle of [$("#theme"), $("#loginTheme")]) {
    toggle.innerHTML = icon(dark ? "sun" : "moon");
    toggle.title = dark ? "Use light theme" : "Use dark theme";
    toggle.setAttribute("aria-pressed", String(dark));
  }
}
theme(media.matches);
media.onchange = (e) => theme(e.matches);
$("#theme").onclick = $("#loginTheme").onclick = () => {
  media.onchange = null;
  theme(document.documentElement.dataset.theme !== "dark");
};
$("#refresh").insertAdjacentHTML("afterbegin", icon("refresh"));
$("#exit").innerHTML = icon("exit");
const login = $("#login"),
  submit = $("#login button.primary"),
  hint = $("#loginHint"),
  loginError = $("#loginError");
const bindingKey = "studio.binding";
let mode,
  nextActivity = 0,
  idleTimer;

window.addEventListener("beforeunload", event => {
  if (session && $(".workflow-editor[data-dirty], .workflow-project[data-dirty]")) {
    event.preventDefault();
    event.returnValue = true;
  }
});
function leaveGraph() {
  if ($(".workflow-project[data-writing]")) {
    message("Wait for the workflow change to finish.");
    return false;
  }
  if ($(".workflow-editor[data-dirty], .workflow-project[data-dirty]") &&
      !confirm("Leave this workflow draft? Check that you saved the latest draft first.")) return false;
  if ($("#graph-delivery[data-writing], #graph-designer[data-project-writing]")) {
    message("Wait for the graph decision to finish before leaving.");
    return false;
  }
  if ($("#graph-runtime[aria-busy=true]")) {
    message("Wait for the run receipt before leaving.");
    return false;
  }
  const graph = $("#graph-designer");
  if (graph?.hasAttribute("aria-busy") && !graph.hasAttribute("data-opening")) {
    message("Wait for the graph request to finish before leaving.");
    return false;
  }
  return !graph?.hasAttribute("data-dirty") || confirm("Discard unsaved graph changes?");
}

function clearStudio() {
  resetOperations();
  workflowDrafts.length = 0;
  session = "";
  dialog.close();
  document.body.hidden = true;
  location.replace("/");
}
window.addEventListener("pagehide", () => {
  if (session) document.body.hidden = true;
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted) clearStudio();
});

$("#exit").onclick = async () => {
  if (!leaveGraph()) return;
  if (draft && !confirm("Discard the unsent draft and end this session?"))
    return;
  if (mode === "key") return clearStudio();
  $("#exit").disabled = true;
  try {
    await post("/auth/logout", {});
    clearStudio();
  } catch {
    message(
      "Could not confirm sign-out. Check the connection and end the session again.",
    );
    $("#exit").disabled = false;
  }
};
const pages = [
  "Overview",
  "Ecosystem",
  "Agents",
  "Workflows",
  "Workbench",
  "Operations",
  "Capabilities",
  "Control Center",
  "Access policy",
  "Review inbox",
  "Audit",
];
function api(action, body = {}) {
  return post("/api/" + action, body);
}
async function post(path, body, authenticated = true) {
  const response = await fetch(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(authenticated && { Authorization: "Bearer " + session }),
      ...(authenticated && projectScope && { "X-Maple-Project": projectScope }),
    },
    body: path === "/api/graph-designer" && typeof body === "string" ? body : JSON.stringify(body),
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
  });
  if (authenticated && response.status === 403 && (mode !== "key" || data)) {
    // A refused lab decision does not invalidate the separate Studio session.
    if (mode === "key" && ((data?.labReview && path === "/api/lab-review") ||
        (data?.labSubmissions && path === "/api/submissions")) &&
        (await response.json().catch(() => null))?.reviewRefused === true)
      throw Error("reviewRefused");
    clearStudio();
  }
  if (!response.ok) throw Error(String(response.status));
  return response.json();
}
function message(text = "", success = false, retry = false) {
  status.className = success ? "success" : "";
  status.replaceChildren();
  if (text) {
    const span = document.createElement("span");
    span.textContent = text;
    status.append(span);
    if (retry) status.insertAdjacentHTML("beforeend", btn("Retry", "retry"));
  }
}
function failed(error) {
  return (
    {
      400: "Check the policy fields and current version before retrying.",
      403: "Access refused. Check your session key and login.",
      429: "Too many attempts. Wait a minute before trying again.",
      422: "A value exceeds browser precision. Use the operator console to review it.",
      409: "Policy changed or proposal expired. Refresh and inspect the current version.",
    }[error.message] ||
    "Studio could not confirm the result. Check the connection and refresh before retrying."
  );
}
function monitoring() {
  return view === "Operations" || view === "Control Center";
}

async function sendControl(body) {
  if (loading || busy || view !== "Control Center") return;
  busy = true;
  try {
    await api("control", body);
    await refresh(false, ["request", "requeue", "pool_request", "life_pause", "life_resume", "life_revoke", "life_rotate"].includes(body.op) ? "Request recorded." : "Decision recorded.");
  } catch {
    if (session) message(body.op.startsWith("life_") ?
      "Could not confirm the change. Refresh and check Agent lifecycle before trying again." :
      body.op.startsWith("pool_") ?
      "Could not confirm the change. Refresh and check Job scheduler before trying again." :
      "Could not confirm the change. Refresh and check incident activity before trying again.", false, true);
  } finally {
    busy = false;
  }
}

async function refresh(auto = false, success = "", fromMonitor = false) {
  if (
    loading ||
    (auto && (!data || pollPaused()))
  )
    return;
  if (!auto && !leaveGraph()) return;
  if (!auto && $("#agent-build[aria-busy], #agent-fleet[aria-busy=true]")) return;
  if (!auto && $("#agent-fleet[data-dirty]")) {
    message("Save or cancel managed agent edits before refreshing.");
    return;
  }
  if (!auto && $("#agent-build form[data-command=configure] .primary:enabled")) {
    $("#agent-build [role=status]").textContent = "Save or cancel your draft edits before refreshing.";
    return;
  }
  // Retry clears its error message before the new snapshot arrives. Keep
  // the visible draft read-only until the loading guard will accept actions.
  const guard = fromMonitor || (!auto && data && (view === "Access policy" || $("#agent-build, #graph-delivery, .workflow-editor, .workflow-project")));
  if (guard) {
    main.inert = true;
    main.setAttribute("aria-busy", "true");
  }
  loading = true;
  $("#refresh").disabled = true;
  if (data && !auto) message("Refreshing project…");
  try {
    if (monitoring()) {
      const control = view === "Control Center";
      const root = control ? $("#control") : $("#operations");
      root.setAttribute("aria-busy", "true");
      try {
        const sample = await api(control ? "control" : "operations");
        if (!session || !root.isConnected) return;
        if (control) renderControl(root, sample, sendControl);
        else renderOperations(root, sample, route?.label);
        $("#stamp").textContent = "Sampled " + new Date(sample.at).toLocaleTimeString();
        message(success, !!success);
      } catch {
        if (!session || !root.isConnected) return;
        if (!root.querySelector(".ops-grid, .control-view")) {
          root.replaceChildren();
          $("#stamp").textContent = "No sample";
        }
        message(
          root.childElementCount
            ? view + " refresh failed. The previous sample is shown."
            : "Could not load " + view + ". Check the connection and retry.",
          false,
          true,
        );
      } finally {
        root.removeAttribute("aria-busy");
      }
      return;
    }
    const next = await api("snapshot");
    if (auto && (dialog.open || draft || busy || $("#graph-delivery, .workflow-editor, .workflow-project"))) return;
    // Lease polling must not tear down a draft, confirmation or request in flight.
    const keepDraft = auto && ["tenant", "workspace", "role"].every(key => data[key] === next[key])
      ? $("#agent-workspace") : null;
    const changed = JSON.stringify(data) !== JSON.stringify(next);
    data = next;
    lastRead = new Date().toLocaleTimeString();
    $("#stamp").textContent = "Updated " + lastRead;
    $("#login").hidden = true;
    $("#shell").hidden = false;
    if (stale || !auto) message(success, !!success);
    stale = false;
    if (changed || !auto || view === "Access policy") render(keepDraft);
  } catch (error) {
    if (!data) {
      session = "";
      throw error;
    } else {
      stale = true;
      message(
        "Showing data from " + lastRead + ". " + failed(error),
        false,
        true,
      );
    }
  } finally {
    loading = false;
    queueMicrotask(resumeNavigation);
    $("#refresh").disabled = false;
    if (guard) {
      main.inert = false;
      main.removeAttribute("aria-busy");
      if (session && document.activeElement === document.body)
        main.focus({ preventScroll: true });
    }
  }
}
$("#refresh").onclick = () => {
  if (view === "Ecosystem" && $("#ecosystem")) {
    $("#harness-workspace")?.dispatchEvent(new Event("refresh-harness"));
    $("#managed-playground")?.dispatchEvent(new Event("refresh-agents"));
    $("#ecosystem").dispatchEvent(new Event("refresh-directory"));
    return;
  }
  if (view === "Workbench" && !route)
    benchView = $("#workbench .bench-tools [aria-pressed=true]")?.textContent;
  return refresh();
};

function resetIdleTimer() {
  clearTimeout(idleTimer);
  idleTimer = setTimeout(clearStudio, 15 * 60_000);
}
async function activity(event) {
  if (!event.isTrusted || performance.now() < nextActivity) return;
  nextActivity = performance.now() + 60_000;
  try {
    await post("/auth/activity", {});
    resetIdleTimer();
  } catch {
    message(
      "Could not confirm activity. Check the connection before your session expires.",
    );
  }
}
function pollPaused() {
  return Boolean(main.querySelector(".scope-review, #graph-delivery")) || view === "Ecosystem" || view === "Workbench" || busy || dialog.open || document.querySelector(".control-view dialog[open]") || (draft && !monitoring()) || document.hidden;
}
async function poll() {
  if ($("#project-dialog")?.open) return;
  if (mode === "key" || !pollPaused())
    return refresh(true);
  // Validate the session without interrupting an edit or extending idle time.
  try {
    await post("/auth/check", {});
  } catch {
    message("Could not check the session. Check the connection and refresh.");
  }
}

async function startSingleSignOn() {
  const binding = Array.from(
    crypto.getRandomValues(new Uint8Array(32)),
    (value) => value.toString(16).padStart(2, "0"),
  ).join("");
  const { url } = await post("/auth/start", { binding }, false);
  const target = new URL(url);
  if (target.protocol !== "https:") throw Error("Invalid provider");
  sessionStorage.setItem(bindingKey, binding);
  location.assign(target.href);
}

async function signIn(callback) {
  if (submit.disabled) return;
  const label = submit.textContent;
  submit.disabled = true;
  submit.textContent = "Connecting…";
  loginError.textContent = "";
  try {
    if (mode === "key") {
      session = $("#key").value.trim();
      $("#key").value = "";
    } else if (mode === "local") {
      const credentials = {
        username: $("#username").value.trim(),
        password: $("#password").value,
        code: $("#code").value,
      };
      $("#password").value = $("#code").value = "";
      session = (await post("/auth/login", credentials, false)).token;
    } else if (callback) {
      session = (await post("/auth/finish", callback, false)).token;
    } else {
      await startSingleSignOn();
      return;
    }
    if (typeof session !== "string" || !session) throw Error("Missing token");
    workflowDrafts.length = 0;
    let catalog;
    if (projectsEnabled) {
      projectScope = "";
      catalog = await api("projects");
      if (!catalog.last) throw Error("no-project");
      projectScope = catalog.last;
    }
    await refresh();
    if (catalog) {
      const picker = $("#project-picker");
      $(".scope").hidden = true;
      picker.hidden = false;
      mountProjects(picker, { ...catalog, active: projectScope },
        async (body) => {
          const updated = await api("projects", body);
          if (updated.active !== projectScope) {
            clearStudio();
            throw Error("403");
          }
          return updated;
        }, () => clearStudio(), () => leaveGraph() && (!draft || confirm("Discard the unsent draft and switch projects?")));
    }
    main.focus({ preventScroll: true });
    setInterval(poll, 30_000);
    if (mode !== "key") {
      resetIdleTimer();
      setTimeout(clearStudio, 8 * 60 * 60_000);
      for (const type of ["keydown", "pointerdown", "wheel"])
        document.addEventListener(type, activity, { passive: true });
    }
  } catch (error) {
    session = "";
    submit.disabled = false;
    submit.textContent = label;
    loginError.textContent =
      error.message === "no-project"
        ? "No authorized project is connected. Ask the project owner to grant access."
        : error.message === "429" || mode === "key"
        ? failed(error)
        : mode === "local"
          ? "Sign-in failed. Check your username and password and enter a new code."
          : "Single sign-on failed. Start again in this tab.";
    login.querySelector("input:enabled, button.primary").focus();
  }
}

async function initialize() {
  let callback;
  try {
    if (location.pathname === "/auth/callback") {
      const params = new URLSearchParams(location.search);
      history.replaceState(null, "", "/");
      const binding = sessionStorage.getItem(bindingKey);
      sessionStorage.removeItem(bindingKey);
      callback = {
        binding,
        code: params.get("code"),
        state: params.get("state"),
      };
      if (
        !binding ||
        !callback.code ||
        !callback.state ||
        params.has("error") ||
        params.getAll("code").length !== 1 ||
        params.getAll("state").length !== 1
      )
        throw Error("Invalid callback");
    }
    const response = await fetch("/auth/mode", {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
    if (!response.ok) throw Error(String(response.status));
    const config = await response.json();
    mode = config.mode;
    projectsEnabled = config.projects === true && mode === "key";
    if (
      !["key", "local", "oidc"].includes(mode) ||
      (callback && mode !== "oidc")
    )
      throw Error("Invalid mode");
    if (mode !== "key") {
      $("#loginScope").textContent = [
        config.tenant,
        config.workspace,
        config.role,
      ].join(" · ");
      $("#loginScope").hidden = false;
    }
    if (mode === "key") {
      $("#keyField").hidden = $("#key").disabled = false;
      hint.textContent =
        "Enter the session key from your local Studio terminal. It stays in this tab.";
      submit.textContent = "Open Studio";
    } else if (mode === "local") {
      $("#localFields").hidden = $("#localFields").disabled = false;
      hint.textContent = "Use the six-digit code from your authenticator app.";
      submit.textContent = "Sign in";
    } else {
      hint.textContent =
        "Sign in through your organization and complete multifactor authentication.";
      submit.textContent = "Continue with single sign-on";
    }
    login.onsubmit = (event) => {
      event.preventDefault();
      signIn();
    };
    submit.hidden = submit.disabled = false;
    if (callback) await signIn(callback);
    else login.querySelector("input:enabled, button.primary").focus();
  } catch (error) {
    hint.textContent = "";
    loginError.textContent =
      error.message === "429"
        ? failed(error)
        : "Could not start sign-in. Check the connection and try again.";
    submit.hidden = submit.disabled = false;
    submit.textContent = "Try again";
    login.onsubmit = (event) => {
      event.preventDefault();
      location.replace("/");
    };
    submit.focus();
  }
}
initialize();
function topology() {
  const agents = data.agents.slice(0, 4);
  if (!agents.length) return note("No agents registered for this project.");
  const lines = agents
    .map(
      (_, i) =>
        '<path d="M0 50 C55 50 45 ' +
        ((i + 0.5) * 100) / agents.length +
        " 100 " +
        ((i + 0.5) * 100) / agents.length +
        '"/>',
    )
    .join("");
  return (
    '<div class="topology"><svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">' +
    lines +
    '</svg><div class="hub"><span class="tile">' +
    icon("Agents") +
    "</span>" +
    control(data.workspace, "Project") +
    "</div><div>" +
    agents
      .map(
        (a) =>
          '<div class="agent"><span class="tile blue">' +
          icon("agent") +
          "</span>" +
          control(a.id, a.capabilities[0] || "No capability") +
          '<span role="img" aria-label="' +
          (a.active ? "Active" : "Expired") +
          '" class="dot ' +
          (a.active ? "" : "inactive") +
          '"></span></div>',
      )
      .join("") +
    "</div></div>"
  );
}
function decisions() {
  const rows = Object.entries(data.nodes).sort();
  if (!rows.length) return note("No retained decisions.");
  return (
    '<div class="bars"><div class="legend"><span><i class="dot"></i>Allowed</span><span><i class="dot"></i>Denied</span></div>' +
    rows
      .map(([key, r]) => {
        const ratio = (r.allowed / (r.allowed + r.denied || 1)) * 100;
        return (
          '<div class="bar"><div class="row"><b>' +
          escape(key) +
          "</b><small>" +
          r.allowed +
          " allowed · " +
          r.denied +
          ' denied</small></div><svg aria-hidden="true"><rect width="100%" height="10" class="deny"/><rect width="' +
          ratio +
          '%" height="10"/></svg></div>'
        );
      })
      .join("") +
    "</div>"
  );
}
const filters = Object.fromEntries(
  ["Capabilities", "Agents", "Workflows"].map(name => [name, { text: "", scope: "" }]),
);
function finder() {
  const [hint, label, values] = {
    Agents: ["Agent ID or capability", "Lease", ["Active", "Expired"]],
    Workflows: ["Run ID, workflow, task or agent", "State", data.runs.map(r => r.state)],
    Capabilities: ["Feature, product or task", "Access", capabilities(data).map(c => c.scope)],
  }[view];
  const options = new Set(values);
  if (filters[view].scope) options.add(filters[view].scope);
  return '<div class="finder" role="search"><label>Search ' + view.toLowerCase() +
    '<input id="findText" type="search" autocomplete="off" maxlength="128" placeholder="' +
    hint + '"></label><label>' + label + '<select id="findScope"><option value="">All</option>' +
    [...options].map(value => '<option value="' + escape(value) + '">' + escape(value.replaceAll("_", " ")) + '</option>').join("") +
    '</select></label><button id="clearFind" type="button">Clear filters</button></div>' +
    '<p id="found" role="status"></p><div id="results"></div>';
}

const benchSections = {
  "Site assistants": "Eval lab",
  "Browser agents": "Web report",
  "Agent and workflow evaluation": "Evals & Observe",
  "Connector catalog": "Connect",
  "Mailbox protocol": "Mailbox",
  "Graph design": "Graph lab",
  "Scenario testing": "Graph lab",
  "Backup and restore": "Recovery",
};
function filterResults() {
  const { text, scope, agent } = filters[view];
  const term = text.trim().toLowerCase();
  const contains = value => String(value).toLowerCase().includes(term);
  const match = (state, fields) => (!scope || state === scope) && fields.some(contains);
  let total, count, html;
  if (view === "Capabilities") {
    const catalog = capabilities(data);
    const found = catalog.filter(c => match(c.scope, [c.name, c.area, c.description, c.target || ""]));
    total = catalog.length;
    count = found.length;
    html = panel("Capability map", "Access describes the entry point. Availability depends on configuration.",
      found.map(c => row(control(c.name, c.area), '<div class="explain">' + escape(c.description) + '</div>',
        c.target ? btn((c.scope === "Check setup" ? "Check " : "Open ") + c.target, benchSections[c.name] ? "bench:" + benchSections[c.name] : c.target, "link", "arrow", "feature:" + c.name) : control(c.scope)
      )).join("") || note("No matching capabilities. Change the filters."));
  } else if (view === "Agents") {
    total = data.agents.length;
    count = 0;
    const build = route?.label !== "Running Agents";
    const active = data.agents.filter(a => a.active).length;
    const assignments = new Map();
    if (build) for (const run of data.runs) {
      for (const id of new Set(run.tasks.map(task => task.agent)))
        assignments.set(id, (assignments.get(id) || 0) + 1);
    }
    html = panel("Registered agents", build
      ? active + " active leases · " + (total - active) + " expired · First 100 registrations by ID. Assignments reflect up to 50 recent runs."
      : "Select an agent to see its assigned tasks in recent runs.",
      data.agents.map((a, i) => {
        const state = a.active ? "Active" : "Expired";
        if (!match(state, [a.id, ...a.capabilities])) return "";
        count++;
        const runs = assignments.get(a.id) || 0;
        return row(control(a.id, build ? runs + (runs === 1 ? " recent run" : " recent runs") : "Agent"), chip(state, a.active ? "good" : "amber"),
          '<div class="wide">' + (a.capabilities.map(escape).join(", ") || "No capabilities advertised") + '</div>',
          '<div class="agent-tools">' +
          btn("Inspect agent", "agent:" + i, "link", "", "inspect-agent:" + a.id) +
          btn("Assigned runs", "assigned:" + i, "link", "arrow", "agent:" + a.id) + "</div>");
      }).join("") || note(total ? "No matching agents. Change the filters." : "No registered agents."));
  } else {
    total = data.runs.length;
    const indices = new Set();
    data.runs.forEach((r, i) => {
      if (agent && !r.tasks.some(t => t.agent === agent)) return;
      if (match(r.state, [r.id, r.workflow, ...r.tasks.flatMap(t => [t.name, t.agent || ""])])) indices.add(i);
    });
    count = indices.size;
    html = workflows(undefined, total ? indices : null);
  }
  $("#found").textContent = count + " of " + total + " " + (view === "Workflows" ? "runs" : view.toLowerCase()) +
    (agent ? " · Assigned to " + agent : "");
  $("#results").innerHTML = html;
}

function workflows(limit, matches) {
  const rows = data.runs
    .slice(0, limit)
    .map((r, i) => matches && !matches.has(i) ? "" :
      row(
        control(r.workflow, "Run " + r.id.slice(0, 8)),
        chip(
          r.state.replaceAll("_", " "),
          tone(r.state),
        ),
        '<div><span class="track">' +
          r.tasks
            .map((t) => {
              const label = escape(t.name + " · " + t.state.replaceAll("_", " "));
              return '<i role="img" aria-label="' + label + '" title="' + label +
                '" class="' + escape(t.state) + '"></i>';
            })
            .join("") +
          "</span><small>" +
          r.tasks.length +
          (r.tasks.length === 1 ? " recorded task" : " recorded tasks") +
          "</small></div>",
        control(
          new Date(r.created).toLocaleTimeString(),
          new Date(r.created).toLocaleDateString(),
        ),
        btn("View run", "run:" + i, "link", "", "run:" + r.id),
      ),
    )
    .join("");
  return panel(
    limit ? "Recent workflows" : "Workflow executions",
    "Newest runs first",
    rows || note(matches ? "No matching runs. Change the filters." : "No runs in this project."),
    limit ? btn("All workflows", "Workflows", "link", "arrow") : "",
  );
}
function overview() {
  const metric = (name, label, total, hint, cls = "") =>
    '<div class="metric"><div class="row"><span class="tile ' +
    cls +
    '">' +
    icon(name) +
    "</span>" +
    label +
    "</div><strong>" +
    total +
    "</strong><small>" +
    hint +
    "</small></div>";
  const active = data.agents.filter((a) => a.active).length;
  const totals = Object.values(data.nodes);
  const denied = totals.reduce((n, r) => n + r.denied, 0);
  return (
    '<section class="metrics" aria-label="Project summary">' +
    metric(
      "Agents",
      "Active agents",
      active,
      data.agents.length + " registrations",
    ) +
    metric(
      "Workflows",
      "Workflow runs",
      data.runs.length,
      data.runs.filter((r) => r.state === "succeeded").length + " succeeded",
      "blue",
    ) +
    metric(
      "Review inbox",
      "Pending reviews",
      pending(),
      "Policy version " + data.version,
      "amber",
    ) +
    metric(
      "Audit",
      "Decisions",
      totals.reduce((n, r) => n + r.allowed, denied),
      denied + " denied",
    ) +
    '</section><div class="split">' +
    panel(
      "Agent topology",
      "Project and registered capabilities",
      topology(),
      btn("All agents", "Agents", "link", "arrow"),
    ) +
    panel(
      "Policy decisions",
      "Retained evidence by node",
      decisions(),
      btn("Audit log", "Audit", "link", "arrow"),
    ) +
    "</div>" +
    workflows(4)
  );
}
const pending = () => data.changes.filter((c) => c.status === "pending").length;
const policy = () => ({
  tenant: data.tenant,
  version: data.version,
  grants: clone(data.grants),
  rules: clone(data.rules),
});
function displayExpiry(epoch) {
  return epoch > 253402300799
    ? "After 9999"
    : new Date(epoch * 1000).toLocaleDateString();
}
function access() {
  const edit = data.role === "author",
    item = draft || data;
  const tools = (key, i) =>
    edit
      ? actions(
          btn("Edit", "edit:" + key + ":" + i, "link", "", "edit:" + item.version + ":" + key + ":" + i),
          btn("Remove", "remove:" + key + ":" + i, "link", "", "remove:" + item.version + ":" + key + ":" + i),
        )
      : "";
  const subjects = [...new Set(item.grants.map((g) => g.subject))];
  return (
    (draft
      ? '<div class="panel head">' +
        control(
          "Unsent draft",
          "Based on version " +
            draft.version +
            (draft.version === data.version
              ? ""
              : " · Stale base, discard and reapply changes"),
        ) +
        actions(
          btn("Discard", "discard"),
          btn("Review draft", "diff", "primary"),
        ) +
        "</div>"
      : "") +
    panel(
      "Identity grants",
      "Roles, clearance and expiry",
      item.grants
        .map((g, i) =>
          row(
            control(g.subject, g.client_id),
            control(g.role, g.purpose),
            control(g.clearance, displayExpiry(g.expires_at)),
            chip(
              g.expires_at * 1000 <= Date.now() ? "Expired" : "Current",
              g.expires_at * 1000 <= Date.now() ? "amber" : "good",
            ),
            tools("grants", i),
          ),
        )
        .join("") || note("No grants. All access is denied."),
      edit ? btn("Add grant", "edit:grants", "primary", "plus") : "",
    ) +
    panel(
      "Operation rules",
      "Exact methods and paths",
      item.rules
        .map((r, i) =>
          row(
            control(r.method, "/" + r.path.join("/")),
            control(r.role, r.purpose),
            control(r.scope, "Scope"),
            escape(r.classification),
            tools("rules", i),
          ),
        )
        .join("") || note("No operations are permitted."),
      edit ? btn("Add rule", "edit:rules", "", "plus") : "",
    ) +
    (edit && subjects.length
      ? panel(
          "Offboard an identity",
          "Remove all grants across clients in a draft.",
          '<div class="pad row">' +
            subjects
              .map((s, i) => btn("Offboard " + s, "offboard:" + i, "", "", "subject:" + s))
              .join("") +
            "</div>",
        )
      : "")
  );
}
let route;
function render(keepDraft = null, deployment) {
  if (data.releaseOnly) {
    $("#workspace").textContent = data.workspace;
    $("#role").textContent = "Release " + data.role;
    $("#initial").textContent = data.role[0].toUpperCase();
    $("#tenant").textContent = data.tenant;
    $("#section").textContent = "Settings / Environments";
    $("aside nav").innerHTML = '<h2>Settings</h2><a href="#main" aria-current="page">Environments</a>';
    $("#refresh").hidden = $("#stamp").hidden = true;
    main.innerHTML = '<div class="title"><div><h1>Environments</h1><p></p></div></div><section id="production-runtime"></section>';
    $(".title p").textContent = data.tenant + " / " + data.workspace + " · Release " + data.role;
    mountProduction($("#production-runtime"), body => api("graph-runtime", body), data);
    return;
  }
  if (data.role === "administrator") {
    const version = data.version;
    renderDirectory(data, async (command) => {
      if (busy || loading || stale)
        throw Error("Refresh the directory before submitting a change.");
      busy = true;
      $("#refresh").disabled = true;
      try {
        await api("directory", { version, command });
        const pending =
          data.administrator &&
          (command.op === "access" || (command.op === "assign" && command.role));
        await refresh(
          false,
          pending
            ? "Request submitted. Another administrator must approve it in Approvals."
            : "Directory updated.",
        );
      } catch (error) {
        throw Error(
          {
            400: "Check the selected organization, member and field values.",
            409: "This name is taken or the directory changed. Close this form and refresh before trying again.",
          }[error.message] ||
            "Could not confirm the change. Refresh before trying again.",
        );
      } finally {
        busy = false;
        $("#refresh").disabled = false;
      }
    });
    return;
  }
  const active = document.activeElement;
  const focused = active?.dataset?.focusKey || active?.dataset?.action;
  const inMain = main.contains(active);
  const editing = ["findText", "findScope", "clearFind"].includes(active?.id);
  $("#workspace").textContent = data.workspace;
  $("#role").textContent = data.role;
  $("#tenant").textContent = data.tenant;
  $("#initial").textContent = data.role[0].toUpperCase();
  $("#section").textContent = route ? route.group + " / " + route.label : view;
  const activePage = route || destination(pageFor(view), data) || { label: view };
  navigation($("aside nav"), activePage, pending(), icon, escape);
  const views = {
    context: ["Current project · " + escape(data.role) + " · Manual refresh", () => '<div id="context"></div>'],
    Workbench: [
      escape(data.tenant) + " / " + escape(data.workspace) + " · " + escape(data.role) + (route?.label === "Graph Designer" && data.graphRuntime ? " · Registered graphs" : " · Manual refresh"),
      () => '<div id="workbench"></div>',
    ],
    "Control Center": [
      "Cluster health, availability targets and notifications",
      () => '<div id="control"><p role="status">Reading cluster history…</p></div>',
    ],
    Operations: [
      "Project health and incident investigation",
      () => '<div id="operations" aria-live="off"><p role="status">Reading monitoring sources…</p></div>',
    ],
    Ecosystem: [escape(data.tenant) + " / " + escape(data.workspace) + " · Manual refresh", () => '<div id="ecosystem"></div>'],
    Overview: ["Live activity and access decisions", overview],
    Agents: route?.label === "Running Agents"
      ? ["First 100 registrations by ID in this project", finder]
      : [escape(data.tenant) + " / " + escape(data.workspace) + " · " + escape(data.role),
         () => '<div id="agent-workspace"><div id="agent-fleet"></div><div id="agent-build"></div></div>' + finder()],
    Workflows: ["Up to 50 recent runs, newest first", finder],
    Capabilities: ["Find a Studio view or see where to use another MAPLE tool", finder],
    "Access policy": [
      "Version " +
        data.version +
        " · " +
        (data.role === "author"
          ? "Changes require independent approval"
          : data.role === "reader"
            ? "Read only"
            : "Reviewer access"),
      access,
    ],
    "Review inbox": [
      "Proposals in the retention window",
      () =>
        panel(
          "Policy changes",
          pending() + " pending review",
          data.changes
            .map((c, i) =>
              row(
                control(c.id.slice(0, 8), "Change"),
                control(c.author, "Author"),
                "Base v" + c.base,
                chip(
                  c.status,
                  tone(c.status),
                ),
                btn("Inspect", "inspect:" + i, "", "", "change:" + c.id),
              ),
            )
            .join("") || note("No retained proposals."),
        ),
    ],
    Audit: [
      "Aggregate decisions for the current tenant",
      () =>
        panel(
          "Decisions by node",
          "No subjects, request paths or payloads are exported.",
          decisions(),
          btn("Export JSON", "export", "primary", "download"),
        ) +
        panel(
          "Evidence scope",
          "",
          note(
            "Counts cover retained policy decisions. An allowed decision does not prove workflow completion. Compare with workflow receipts before reporting.",
          ),
        ),
    ],
  };
  const [subtitle, content] = views[view];
  const queue = $("#workbench")?.dataset.queue;
  const draftFocus = keepDraft?.contains(active);
  main.innerHTML =
    '<div class="title"><div><h1>' +
    escape(route?.label || view) +
    "</h1><p>" +
    (route?.description ? escape(route.description) : subtitle) +
    "</p></div>" +
    (monitoring() ? "" : chip("Policy v" + data.version, "blue")) +
    "</div>" +
    (route?.label === "Human Approvals" && data.labSubmissions ? panel("Workflow decisions","Separate review credential required",note("Open the submission queue to inspect the exact draft."),btn("Open submissions","bench:Submissions")) : "") +
    content();
  if (data.graphLifecycle && ["Workflow Runs", "Human Approvals", "Observe", "Evals"].includes(route?.label)) {
    const controls = document.createElement("div"), page = route.label, role = data.role;
    main.firstElementChild.after(controls);
    if (page === "Workflow Runs" || page === "Human Approvals") {
      const host = document.createElement("div");
      controls.before(host);
      mountDelivery(host, role, api, page, deployment);
    }
    import("./graph-operations.js").then(({ mountOperations }) => {
      if (controls.isConnected) return mountOperations(controls, role, api, page);
    }).catch(() => { controls.textContent = "Worker controls unavailable. Refresh to retry."; });
  }
  if (keepDraft && $("#agent-workspace")) {
    $("#agent-workspace").replaceWith(keepDraft);
    if (draftFocus) active.focus({preventScroll:true});
  } else if ($("#agent-workspace")) {
    const workspace = $("#agent-workspace"), scope = data;
    // Both editors spend from one monotonic lab counter. Keep their version
    // fences independent and never refresh a form just to update its meter.
    let used = 0;
    const agentApi = async (path, command) => {
      const result = await api(path, command);
      const limits = path === "agent-fleet" ? result.limits : result.settings;
      if (workspace.isConnected && Number.isSafeInteger(limits?.used) &&
          ["tenant", "workspace", "role"].every(k => scope[k] === result[k])) {
        used = Math.max(used, limits.used);
        limits.used = used;
        workspace.dataset.used = String(used);
        for (const meter of workspace.querySelectorAll("[data-agent-usage]"))
          meter.textContent = String(used);
      }
      return result;
    };
    mountFleet($("#agent-fleet"), scope, agentApi, escape);
    mountAgentBuild($("#agent-build"), scope, agentApi, escape);
  }
  if (view === "context") mountContext($("#context"), data, mode, route.label, api);
  if (view === "context" && route.label === "Environments" && data.productionRuntime) {
    const host = document.createElement("section");
    host.id = "production-runtime";
    $("#context").before(host);
    mountProduction(host, body => api("graph-runtime", body));
  }
  if (["Compliance", "Guardrails", "Audit Logs"].includes(route?.label)) {
    const assurance = document.createElement("div");
    main.firstElementChild.after(assurance);
    mountAssurance(assurance, data, route.label, api);
  }
  if (view === "Ecosystem" && route?.label === "Agent Harness" &&
      ["author", "reviewer"].includes(data.role)) {
    const panel = document.createElement("div"), exercise = $("#ecosystem");
    panel.id = "harness-workspace";
    exercise.before(panel);
    panel.addEventListener("harness-work", () => exercise.dispatchEvent(new Event("refresh-directory")));
    exercise.addEventListener("exercise-complete", () => panel.dispatchEvent(new Event("sync-harness-budget")));
    mountHarness(panel, data, api, escape);
  }
  if (view === "Ecosystem" && route?.label === "Agent Playground" && data.role === "author") {
    const panel = document.createElement("div"), practice = $("#ecosystem");
    panel.id = "managed-playground";
    practice.before(panel);
    panel.addEventListener("preview-complete", () => practice.dispatchEvent(new Event("refresh-directory")));
    practice.addEventListener("practice-complete", () => panel.dispatchEvent(new Event("sync-budget")));
    mountPlayground(panel, data, api, escape);
  }
  if (view === "Ecosystem") mountEcosystem($("#ecosystem"), data, api, act, escape, route);
  if (view === "Workbench") {
    const workbench = $("#workbench");
    workbench.classList.toggle("focused-workbench", Boolean(route));
    mountWorkbench(workbench, data, api, benchView, queue, route?.label, workflowDrafts);
  }
  if (view in filters) {
    const query = $("#findText");
    const scope = $("#findScope");
    query.value = filters[view].text;
    const activeOnly = route?.label === "Running Agents";
    scope.disabled = activeOnly;
    scope.value = activeOnly ? "Active" : filters[view].scope;
    const update = () => {
      filters[view] = { ...filters[view], text: query.value, scope: scope.value };
      filterResults();
    };
    query.oninput = scope.onchange = update;
    $("#clearFind").onclick = () => {
      delete filters[view].agent;
      query.value = "";
      scope.value = activeOnly ? "Active" : "";
      update();
      query.focus();
    };
    filterResults();
    if (editing) {
      const field = document.getElementById(active.id);
      field.focus({ preventScroll: true });
      if (field === query) field.setSelectionRange(active.selectionStart, active.selectionEnd);
    }
  }
  if (focused) {
    const container = inMain ? main : $("#shell");
    const replacement = Array.from(container.querySelectorAll("[data-action]"))
      .find(el => (el.dataset.focusKey || el.dataset.action) === focused &&
        el.textContent === active.textContent);
    (replacement || main).focus({ preventScroll: true });
  }
}
function modal(title, body, buttons = "") {
  dialog.innerHTML =
    '<div class="head"><h2 id="dialogTitle">' +
    title +
    "</h2>" +
    btn("Close", "close") +
    "</div>" +
    body +
    '<p class="error" id="dialogError" role="alert"></p>' +
    (buttons ? actions(buttons) : "");
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  dialog.querySelector("input,select,button")?.focus();
}
function agentDetail(agent) {
  const assigned = data.runs.flatMap(run => run.tasks
    .filter(task => task.agent === agent.id)
    .map(task => ({run,task})));
  const completed = assigned.filter(({task}) => task.state === "completed").length;
  const failed = assigned.filter(({task}) => task.state === "failed").length;
  const uncertain = assigned.filter(({task}) => task.state === "uncertain").length;
  const decided = completed + failed;
  const outcome = decided ? (100 * completed / decided).toFixed(1) + "% completed among completed and failed tasks" :
    "No completed or failed tasks in this sample";
  modal("Agent details",
    control(agent.id, agent.active ? "Active lease" : "Expired lease") +
    "<h3>Capabilities</h3>" + note(agent.capabilities.join(", ") || "None advertised") +
    (route?.label === "Running Agents" ? "" : "<h3>Task outcomes</h3>" +
      note(completed + " completed · " + failed + " failed · " + uncertain + " uncertain. " + outcome)) +
    "<h3>Assigned tasks</h3>" + note(assigned.length + " tasks in the recent run sample") +
    assigned.map(({run,task}) => '<div class="record">' +
      control(task.name, run.workflow + " · " + run.id.slice(0,8)) +
      chip(escape(task.state),tone(task.state)) + "</div>").join(""));
}
function runDetail(run) {
  const stages = [...new Set(run.tasks.map((t) => t.stage))];
  modal(
    "Workflow execution",
    control(run.workflow, run.id) +
      '<p>Recorded stages in order. Tasks in a stage can run in parallel.</p><div class="steps">' +
      stages
        .map(
          (n) =>
            '<section class="stage"><h3>Stage ' +
            (n + 1) +
            "</h3>" +
            run.tasks
              .filter((t) => t.stage === n)
              .map(
                (t) =>
                  "<p><b>" +
                  escape(t.name) +
                  "</b><br>" +
                  escape(t.state) +
                  "<br>" +
                  escape(t.agent || "Unassigned") +
                  "</p>",
              )
              .join("") +
            "</section>",
        )
        .join(icon("arrow")) +
      "</div>",
    btn("Export run", "export-run:" + data.runs.indexOf(run), "", "download"),
  );
}
const levels = ["public", "internal", "confidential", "restricted"];
function editor(key, index) {
  const grant = key === "grants";
  const value = (draft || data)[key][index] || {};
  const fields = grant
    ? {
        subject: "Subject",
        client_id: "Client ID",
        role: "Role",
        purpose: "Purpose",
        clearance: levels,
        expires_at: "Expiry (UTC)",
      }
    : {
        role: "Role",
        method: ["GET", "POST"],
        path: "Path, e.g. /healthz",
        scope: "Scope, e.g. health:read",
        purpose: "Purpose",
        classification: levels,
      };
  const inputs = Object.entries(fields)
    .map(([k, v]) => {
      let val = value[k] ?? "";
      if (k === "path" && val) val = "/" + val.join("/");
      if (k === "expires_at" && val && val <= 253402300799)
        val = new Date(val * 1000).toISOString().slice(0, 19);
      if (Array.isArray(v))
        return (
          "<label>" +
          escape(k[0].toUpperCase() + k.slice(1)) +
          '<select name="' +
          k +
          '">' +
          v
            .map(
              (option) =>
                "<option " +
                (val === option ? "selected" : "") +
                ">" +
                option +
                "</option>",
            )
            .join("") +
          "</select></label>"
        );
      return (
        "<label>" +
        v +
        '<input required aria-describedby="dialogError" name="' +
        k +
        '" value="' +
        escape(val) +
        '" ' +
        (k === "expires_at"
          ? 'type="datetime-local" step="1"'
          : k === "path"
            ? 'pattern="/[A-Za-z0-9._:/\\-]+"'
            : 'maxlength="128"') +
        "></label>"
      );
    })
    .join("");
  modal(
    (index === undefined ? "Add " : "Edit ") + (grant ? "grant" : "rule"),
    '<form id="edit"><div class="fields">' +
      inputs +
      '</div><div class="actions"><button class="primary">Save to draft</button></div></form>',
  );
  $("#edit input")?.focus();
  $("#edit").onsubmit = (e) => {
    e.preventDefault();
    const item = Object.fromEntries(new FormData(e.target));
    if (grant) item.expires_at = Date.parse(item.expires_at + "Z") / 1000;
    else item.path = item.path.slice(1).split("/");
    const validId = (v) => /^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$/.test(v);
    if (
      ![item.role, item.purpose].every(validId) ||
      (grant
        ? ![item.subject, item.client_id].every(validId) ||
          !Number.isSafeInteger(item.expires_at) ||
          item.expires_at <= 0
        : !item.path.every(validId) ||
          !/^[a-z][a-z0-9_.-]{0,63}:[a-z][a-z0-9_.-]{0,63}$/.test(item.scope))
    ) {
      dialog.querySelector(".error").textContent =
        "Check identifiers, date and exact path. Use a scope such as health:read.";
      return;
    }
    draft ??= policy();
    draft[key][index ?? draft[key].length] = item;
    dialog.close();
    render();
  };
}
function difference(before, after) {
  let out = "";
  for (const key of ["grants", "rules"]) {
    for (const [old, other, verb] of [
      [before, after, "Remove"],
      [after, before, "Add"],
    ]) {
      const same = (x, y) =>
        Object.keys(x).every(
          (k) => JSON.stringify(x[k]) === JSON.stringify(y[k]),
        );
      for (const item of old[key].filter(
        (x) => !other[key].some((y) => same(x, y)),
      )) {
        out +=
          '<div class="record ' +
          (verb === "Remove" ? "removed" : "") +
          '"><b>' +
          verb +
          " " +
          key.slice(0, -1) +
          "</b><br>" +
          Object.entries(item)
            .map(([k, v]) =>
              escape(
                k.replaceAll("_", " ") +
                  " · " +
                  (Array.isArray(v) ? "/" + v.join("/") : v),
              ),
            )
            .join("<br>") +
          "</div>";
      }
    }
  }
  return out;
}
async function inspect(id) {
  const result = await api("inspect", { change: id });
  review = result;
  const current =
    result.proposal.version === data.version &&
    result.current_version === data.version;
  const editable = data.role === "reviewer" && result.status === "pending";
  const summary = current
    ? difference(data, result.proposal)
    : note(
        "The policy changed. Refresh before review. An older proposal cannot be published.",
      );
  modal(
    "Review proposal",
    control(
      result.author,
      "Base version " + result.proposal.version + " · " + result.status,
    ) +
      (summary ||
        note(
          "No additions or removals. Check full content for order changes.",
        )) +
      "<details><summary>Full proposal</summary><code>" +
      escape(JSON.stringify(result.proposal, null, 2)) +
      "</code></details>",
    editable
      ? btn("Reject", "reject", "danger") +
          (current ? btn("Approve", "approve", "primary") : "")
      : "",
  );
}
function exportReport() {
  const report = {
    generated: new Date().toISOString(),
    scope: "Retained decisions across versions",
    nodes: data.nodes,
  };
  saveJSON(report,"maple-decisions.json");
}
function saveJSON(report, filename) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function pageFor(action) {
  return ({
    Workflows: "Workflow Runs", "Review inbox": "Human Approvals",
    "Access policy": "Access Policies", Audit: "Audit Logs",
    Operations: "Health", "Control Center": "Infrastructure",
  })[action] || action;
}
let benchView;
async function act(action, deployment) {
  // Page actions stay in the tree. Directory tools retain their full utilities.
  const nextRoute = action.startsWith("page:")
    ? destination(action.slice(5), data)
    : route && pages.includes(action) ? destination(pageFor(action), data) : null;
  if (nextRoute?.label === "Workflows" && route?.label === "Workflows" &&
      $(".workflow-editor, .workflow-project")) return;
  if(nextRoute) action=nextRoute.target;
  if (pages.includes(action) || action === "context" || action.startsWith("bench:")) {
    if (!leaveGraph()) return;
    if ($("#managed-playground[aria-busy=true] .pg-controls:not([hidden])")) {
      $("#managed-playground [role=status]").textContent = "Wait for the playground request to finish before leaving.";
      return;
    }
    if ($("#agent-fleet[data-submitting]")) {
      $("#agent-fleet [role=status]").textContent = "Wait for the agent change to finish before leaving.";
      return;
    }
    if ($("#agent-fleet[data-dirty]") && !confirm("Discard unsaved definition changes?")) return;
  }
  if (action === "Workbench" && view === "Workbench" && !route) return;
  if (action.startsWith("bench:")) {
    benchView = action.slice(6);
    action = "Workbench";
  } else if (pages.includes(action)) benchView = undefined;
  if (pages.includes(action) || action==="context") {
    if (route?.label === "Running Agents") filters.Agents = {text:"",scope:""};
    route = nextRoute;
    if (action === "Agents" && route) {
      filters.Agents = {text:"", scope:route.label === "Running Agents" ? "Active" : ""};
    }
    const leavingOperations = monitoring();
    view = action;
    window.scrollTo(0, 0);
    if (!stale) message();
    render(null, deployment);
    main.focus({ preventScroll: true });
    if (monitoring()) {
      $("#stamp").textContent = "Sampling…";
      await refresh();
    } else if (leavingOperations) {
      resetOperations();
      $("#stamp").textContent = "Updated " + lastRead;
      if (view !== "Workbench" && view !== "Ecosystem") await refresh(false, "", true);
    }
    return;
  }
  const [verb, key, index] = action.split(":");
  if (verb === "retry") return refresh();
  if (verb === "close") return dialog.close();
  if (verb === "export") return exportReport();
  if (verb === "agent") return agentDetail(data.agents[key]);
  if (verb === "export-run") {
    const {id,workflow,state,created,tasks} = data.runs[key];
    return saveJSON({id,workflow,state,created,tasks:tasks.map(({name,stage,state,agent}) =>
      ({name,stage,state,agent}))}, "maple-run.json");
  }
  if (verb === "assigned") {
    filters.Workflows = { text: "", scope: "", agent: data.agents[key].id };
    return act("Workflows");
  }
  if (verb === "run") return runDetail(data.runs[key]);
  if (verb === "edit") {
    if (
      key === "grants" &&
      index !== undefined &&
      (draft || data).grants[index].expires_at > 253402300799
    ) {
      message(
        "Expiry is beyond the date editor range. Use the operator console.",
      );
      return;
    }
    return editor(key, index);
  }
  if (verb === "discard")
    return modal(
      "Discard this draft?",
      note("The published policy will stay unchanged."),
      btn("Discard draft", "reset", "danger"),
    );
  if (verb === "reset") {
    draft = null;
    dialog.close();
    render();
    return;
  }
  if (verb === "remove" || verb === "offboard") {
    draft ??= policy();
    if (verb === "remove") draft[key].splice(Number(index), 1);
    else {
      const target = [...new Set(draft.grants.map((g) => g.subject))][key];
      draft.grants = draft.grants.filter((g) => g.subject !== target);
    }
    // A removed row must never pass keyboard focus to its successor.
    main.focus({ preventScroll: true });
    render();
    message("Draft updated. Review it before submitting.", true);
    return;
  }
  if (verb === "diff") {
    const delta = difference(data, draft);
    const changed = draft.version === data.version && delta;
    return modal(
      "Review draft",
      changed ? delta : note("No changes or stale version. Check your draft."),
      changed ? btn("Submit proposal", "submit", "primary") : "",
    );
  }
  if (verb === "submit") {
    await api("propose", { draft });
    draft = null;
    dialog.close();
    if (route) route = destination("Human Approvals", data);
    view = "Review inbox";
    return refresh(false, "Proposal submitted");
  }
  if (verb === "inspect") return inspect(data.changes[key].id);
  if (["approve", "reject"].includes(verb)) {
    operation = verb === "approve";
    return modal(
      operation ? "Publish this policy?" : "Reject this proposal?",
      control(review.change, "Base version " + review.proposal.version) +
        (operation
          ? note("Approval replaces the current policy for all listeners.")
          : note("This closes the proposal without changing access.")),
      btn(
        operation ? "Confirm approval" : "Confirm rejection",
        "decide",
        operation ? "primary" : "danger",
      ),
    );
  }
  if (verb === "decide") {
    await api("decide", {
      change: review.change,
      confirmation: review.confirmation,
      approve: operation,
    });
    dialog.close();
    return refresh(
      false,
      operation ? "Proposal approved" : "Proposal rejected",
    );
  }
}
// Only sidebar navigation can wait for an in-flight read. Never queue a mutation.
let waitingPage;
function resumeNavigation() {
  if (!waitingPage || busy || loading) return;
  const action = waitingPage;
  waitingPage = undefined;
  if (session && !document.querySelector("dialog[open]"))
    dispatchAction(action);
}
document.addEventListener("click", async (event) => {
  const target = event.target.closest("[data-action]");
  if (target?.matches("a[data-action]")) event.preventDefault();
  if (!target) return;
  if (busy || loading) {
    if (target.closest(".studio-tree")) waitingPage = target.dataset.action;
    return;
  }
  await dispatchAction(target.dataset.action, target);
});
async function dispatchAction(action, target) {
  busy = true;
  const request = ["submit", "inspect", "decide"].includes(
    action.split(":")[0],
  );
  if (request) target.disabled = true;
  try {
    await act(action, target?.dataset.deployment);
  } catch (error) {
    if (dialog.open) dialog.querySelector(".error").textContent = failed(error);
    else message(failed(error), false, true);
  } finally {
    busy = false;
    if (request) target.disabled = false;
    resumeNavigation();
  }
}
