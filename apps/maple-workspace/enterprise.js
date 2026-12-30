import { Workspace, labels, begin, finish, loginMode, specialistResults } from "./workspace-sdk.js";

const callback = location.pathname === "/auth/callback" ? new URLSearchParams(location.search) : null;
if (callback) history.replaceState(null, "", "/");
const el = id => document.getElementById(id);
const edits = new Map();
const questions = new Map();
const backups = new Map();
const attempts = new Map();
let sso, client, state, current, poll;
let shownRun;
const stageNames = ["router","researcher","evaluator"];
const statuses = {queued:"Queued", claimed:"Running", completed:"Complete", failed:"Failed",
  uncertain:"Review required", retry_scheduled:"Retry scheduled", recovery_stopped:"Stopped"};

function resetProgress(run) {
  shownRun = run;
  el("trace").hidden = true;
  el("trace").open = false;
  el("events").replaceChildren();
  for (const name of stageNames) {
    el(name).textContent = "Waiting";
    el(name).removeAttribute("data-kind");
  }
}

function progress({revision, stage, kind, attempt}) {
  const label = statuses[kind] ?? kind.replaceAll("_", " ");
  if (stageNames.includes(stage) && statuses[kind]) {
    el(stage).textContent = label;
    el(stage).dataset.kind = kind;
  }
  const entry = document.createElement("li");
  entry.textContent = stage + " · " + label + (attempt ? " · attempt " + attempt : "");
  el("events").append(entry);
  el("traceLabel").textContent = "Run events (" + revision + ")";
  el("trace").hidden = false;
}

function runtimeView() {
  const runtime = state.runtime;
  const active = Boolean(runtime && state.role === "author");
  el("runtime").hidden = !active;
  for (const id of ["file","fileHint"]) el(id).hidden = active;
  document.querySelector('label[for="file"]').hidden = active;
  if (!active) return;
  el("model").textContent = runtime.model ?? "Handbook only";
  el("pendingRun").hidden = !runtime.pending;
  el("pendingText").textContent = runtime.pending ? "Unfinished request · " + runtime.pending.question : "";
  if (!working && shownRun !== current?.runId) resetProgress();
  if (!working && current && (!shownRun || el("trace").hidden)) {
    for (const name of stageNames) {
      el(name).textContent = "Complete";
      el(name).dataset.kind = "completed";
    }
  } else if (!working && !shownRun) resetProgress();
}
let busy = false, stale = false, working = false;

function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  el("logo").src = dark ? "/logo-dark.png" : "/logo-light.png";
  el("theme").setAttribute("aria-pressed", String(dark));
}
try { theme(sessionStorage.getItem("workspaceTheme") === "dark"); } catch { theme(false); }
el("theme").onclick = () => {
  const dark = !document.documentElement.classList.contains("dark");
  theme(dark);
  try {
    if (dark) sessionStorage.setItem("workspaceTheme", "dark");
    else sessionStorage.removeItem("workspaceTheme");
  } catch { /* Keep the in-memory preference if storage is disabled. */ }
};

function message(text, error = false) {
  const target = el(state ? "notice" : "loginNote");
  target.classList.toggle("error", error);
  target.textContent = text;
}

function controls() {
  for (const node of document.querySelectorAll("#desk button, #desk input, #desk select, #draft, #refresh, #signin input, #login")) {
    node.disabled = busy;
  }
  if (state?.runtime?.pending) el("ask").disabled = true;
  if (stale) {
    el("resume").disabled = true;
    for (const id of ["ask", "submit", "reject", "approve", "archive"]) el(id).disabled = true;
  }
}

function showList() {
  const view = el("view").value;
  const search = el("search").value.trim().toLowerCase();
  const matches = state.items.filter(item => {
    if (view === "active" && item.archived || view === "archived" && !item.archived ||
        view === "pending" && item.status !== "pending") return false;
    return [item, ...(item.history ?? [])].some(turn =>
      [turn.question, turn.draft, turn.source].some(field => field.toLowerCase().includes(search)));
  });
  const focused = document.activeElement;
  const focusId = el("threads").contains(focused) ? focused.value : null;
  el("count").textContent = matches.length ? matches.length + " of " + state.items.length + (state.items.length === 1 ? " conversation" : " conversations")
    : search ? "No matches in this list." : view === "pending" ? "Inbox empty." : "No conversations here yet.";
  el("threads").replaceChildren();
  for (const item of matches) {
    const button = document.createElement("button");
    const question = document.createElement("span");
    const status = document.createElement("small");
    question.textContent = item.question;
    status.textContent = (item.archived ? "Archived" : labels[item.status]) + " · Revision " + item.revision;
    button.append(question, status);
    button.value = item.threadId;
    button.onclick = () => select(item);
    if (item === current) button.setAttribute("aria-current", "true");
    el("threads").append(button);
    if (focusId === item.threadId) button.focus();
  }
  if (focusId && !focused.isConnected && document.activeElement === document.body) el("view").focus();
  return matches;
}

function detail(item) {
  const author = state.role === "author";
  const editable = author && ["draft", "rejected"].includes(item.status);
  const review = !author && item.status === "pending";
  const { threadId, revision, history = [] } = item;
  el("status").textContent = item.archived ? "Archived" : labels[item.status];
  el("status").dataset.state = item.status;
  el("revision").textContent = "Revision " + revision;
  el("subject").textContent = item.question;
  el("previous").hidden = !history.length;
  el("previous").open = false;
  el("history").replaceChildren();
  for (const prior of history) {
    const row = document.createElement("li");
    const answer = document.createElement("p");
    answer.textContent = prior.draft + (prior.source ? " · " + prior.source : "");
    row.append(prior.question, answer);
    el("history").append(row);
  }
  el("source").textContent = item.source ? "Source · " + item.source : "No supporting evidence found.";
  el("response").hidden = item.status === "miss";
  el("draftLabel").textContent = editable ? "Edit reply" : "Reply";
  el("draft").readOnly = !editable;
  el("draft").value = edits.get(threadId)?.text ?? item.draft;
  el("submit").hidden = !editable;
  el("approve").hidden = el("reject").hidden = !review;
  el("archive").hidden = !author || item.status !== "completed";
  el("archive").textContent = item.archived ? "Restore" : "Archive";
  el("hint").textContent = editable ? "Changes stay in this tab until you submit."
    : review ? "Approval records a local receipt. Rejection returns the reply for changes."
    : item.status === "pending" ? "Waiting for a reviewer." : "";
  el("receipt").textContent = item.receipt ? "Local receipt · " + item.receipt : "";
  const held = [...(backups.get(threadId) ?? [])];
  if (el("compose").hidden && questions.get(threadId)?.text) held.push(questions.get(threadId).text);
  el("unsent").value = held.join("\n\n");
  el("held").hidden = !held.length;
  el("steps").replaceChildren(specialistResults(item.steps));
}

function focusView() {
  el(current ? "subject" : el("compose").hidden ? "emptyTitle" : "question").focus();
}

function select(item, focus = true) {
  current = item;
  runtimeView();
  const author = state.role === "author";
  el("detail").hidden = !item;
  el("compose").hidden = !author || Boolean(item && (!["draft", "miss"].includes(item.status) ||
    item.history?.length >= 7));
  el("empty").hidden = author || Boolean(item);
  const pending = el("view").value === "pending";
  el("emptyTitle").textContent = pending ? "No replies to review" : "No matching replies";
  el("emptyHint").textContent = pending ? "New submissions appear automatically." : "Try another list or search.";
  el("newTitle").hidden = Boolean(item);
  el("questionLabel").textContent = item ? "Follow-up question" : "Question";
  el("question").value = questions.get(item?.threadId)?.text ?? "";
  el("file").value = "";
  const files = questions.get(item?.threadId)?.files;
  if (files?.length) {
    const transfer = new DataTransfer();
    for (const file of files) transfer.items.add(file);
    el("file").files = transfer.files;
  }
  if (item) detail(item);
  showList();
  controls();
  if (focus) {
    if (!stale) message("");
    focusView();
  }
}

el("search").oninput = showList;
el("view").onchange = () => select(showList()[0], false);
el("new").onclick = () => {
  el("view").value = "active";
  el("search").value = "";
  select();
};
el("question").oninput = el("file").onchange = () => {
  questions.set(current?.threadId, { text: el("question").value, files: Array.from(el("file").files) });
};
el("draft").oninput = () => {
  edits.set(current.threadId, { revision: current.revision, text: el("draft").value });
};

function session(snapshot) {
  const author = snapshot.role === "author";
  el("entry").hidden = true;
  el("desk").hidden = el("logout").hidden = el("refresh").hidden = false;
  el("role").textContent = [author ? "Author" : "Reviewer", snapshot.actor, snapshot.tenant].join(" · ");
  el("view").value = author ? "active" : "pending";
  el("new").hidden = !author;
}

function showTools(snapshot) {
  el("tools").textContent = "Available tools · " + (snapshot.tools.join(", ") || "None") +
    (snapshot.tools.includes("inventory.read") ? ". Type /mcp book to check inventory without a file." : "");
}

function reconcile(snapshot) {
  for (const item of snapshot.items) {
    const edit = edits.get(item.threadId);
    if (edit && edit.revision !== item.revision) {
      if (edit.text.trim() && edit.text.trim() !== item.draft) {
        backups.set(item.threadId, [edit.text, ...(backups.get(item.threadId) ?? [])]);
      }
      edits.delete(item.threadId);
    }
  }
}

function apply(snapshot, id) {
  if (!state) session(snapshot);
  const pending = attempts.get(id);
  if (pending && snapshot.items.some(item => item.threadId === pending.threadId &&
      [item, ...(item.history ?? [])].some(turn => turn.runId === pending.runId))) {
    attempts.delete(id);
    questions.delete(id);
    id = pending.threadId;
    el("view").value = "active";
    el("search").value = "";
  }
  state = snapshot;
  reconcile(state);
  showTools(state);
  el("retention").textContent = "Completed conversations move to the archive after " + state.archiveDays + " days.";
  select(state.items.find(item => item.threadId === id), false);
}

async function signOut(revoke, note = "") {
  const previous = client;
  client = state = current = undefined;
  poll?.abort();
  busy = stale = working = false;
  edits.clear();
  questions.clear();
  backups.clear();
  attempts.clear();
  resetProgress();
  el("runtime").hidden = true;
  el("pendingText").textContent = el("model").textContent = "";
  for (const field of document.querySelectorAll("input, textarea")) field.value = "";
  for (const id of ["role", "count", "threads", "notice", "activity", "status", "revision", "subject",
    "history", "source", "receipt", "steps", "tools", "retention", "hint"]) el(id).replaceChildren();
  el("desk").hidden = el("logout").hidden = el("refresh").hidden = true;
  el("entry").hidden = false;
  controls();
  message(note, Boolean(note));
  el("key").focus();
  try {
    await previous?.close(revoke);
  } catch {
    if (!client) message("Signed out locally. Couldn’t confirm sign-out with the launcher.", true);
  }
}
el("logout").onclick = () => void signOut(true);
window.addEventListener("pagehide", () => void signOut(false));

function fail(error) {
  if (error.status === 401 || error.status === 403) {
    void signOut(false, "Access ended. Sign in again.");
    return;
  }
  stale = true;
  message(error.status === 409 ? "This revision changed. Refresh to review the latest version."
    : error.status === 423 ? "The model outcome is uncertain. Stop and ask the lab operator to reconcile it."
    : error.status === 504 ? "Still waiting for workers. Refresh to resume this request."
    : error.status === 429 ? "Workspace limit reached. Check with the lab operator and refresh."
    : "Couldn’t confirm the latest state. Refresh before continuing.", true);
  controls();
}

async function sync() {
  if (!state || poll || stale || (busy && !working) || document.hidden) return;
  const controller = new AbortController();
  poll = controller;
  try {
    const next = await client.read("/state", {}, controller.signal);
    if (controller.signal.aborted) return;
    const activity = next.activity.map(row => row.agent + " running").join(" · ");
    if (el("activity").textContent !== activity) el("activity").textContent = activity;
    if (working || JSON.stringify(next) === JSON.stringify(state)) return;
    const id = current?.threadId;
    const updated = next.items.find(item => item.threadId === id);
    if (current && current.revision !== updated?.revision &&
        (edits.has(id) || questions.has(id) || !updated ||
          current.status === "pending" && updated.status === "pending" ||
          ["draft", "question", "approve", "reject"].includes(document.activeElement.id))) {
      fail({ status: 409 });
      return;
    }
    if (current?.revision === updated?.revision) {
      const archiveChanged = current?.archived !== updated?.archived;
      state = next;
      current = updated;
      runtimeView();
      controls();
      reconcile(state);
      showTools(state);
      if (archiveChanged) detail(updated);
      const matches = showList();
      if (!current && state.role === "reviewer" && matches.length) select(matches[0], false);
    } else apply(next, id);
  } catch (error) {
    if (!controller.signal.aborted && !working) fail(error);
  } finally {
    if (poll === controller) poll = undefined;
  }
}
setInterval(sync, 2000);
document.addEventListener("visibilitychange", sync);

async function perform(path, body = {}, resuming = false) {
  if (busy || (stale && path !== "/state")) return;
  const sessionClient = client;
  poll?.abort();
  busy = true;
  controls();
  message(path === "/work" ? "Finding evidence…" : path === "/state" ? "Refreshing…" : "Saving…");
  try {
    if (path === "/work") {
      const file = el("file").files[0];
      try {
        if (file?.size > 4096) throw new Error("Too large");
        body.document = file ? new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()) : "";
      } catch {
        message("Choose a UTF-8 text file of up to 4,096 bytes.", true);
        return;
      }
      if (sessionClient !== client) return;
      const previous = !resuming && attempts.get(current?.threadId);
      if (previous && previous.parentRunId === body.parentRunId &&
          previous.question === body.question && previous.document === body.document) {
        body = previous;
      }
      if (!resuming) attempts.set(current?.threadId, body);
      if (state.runtime) resetProgress(body.runId);
      working = true;
    }
    const next = working && state.runtime
      ? await sessionClient.stream(body, progress)
      : await sessionClient.read(path, body);
    if (sessionClient !== client) return;
    stale = false;
    if (working) {
      const promptId = body.parentRunId ? body.threadId : undefined;
      if (!resuming || attempts.get(promptId)?.runId === body.runId) {
        attempts.delete(promptId);
        if (questions.get(promptId)?.text.trim() === body.question) questions.delete(promptId);
      }
      el("view").value = "active";
      el("search").value = "";
    }
    if (path === "/archive") el("view").value = body.archived ? "archived" : "active";
    apply(next, body.threadId ?? current?.threadId);
    message(path === "/state" ? "Workspace refreshed." : "");
  } catch (error) {
    if (sessionClient !== client) return;
    if (error.status === 400) message("Check the text and attachment, then try again.", true);
    else fail(error);
  } finally {
    if (sessionClient === client) {
      poll?.abort();
      working = busy = false;
      if (state) runtimeView();
      el("activity").textContent = "";
      controls();
      if (stale) el("refresh").focus();
      else focusView();
    }
  }
}

el("resume").onclick = () => {
  if (state.runtime?.pending) void perform("/work", {...state.runtime.pending}, true);
};
el("refresh").onclick = () => void perform("/state");
el("prompt").onsubmit = event => {
  event.preventDefault();
  const question = el("question").value.trim();
  if (!question) return message("Enter a question.", true);
  void perform("/work", {
    threadId: current?.threadId ?? crypto.randomUUID(), runId: crypto.randomUUID(), question,
    ...(current ? { parentRunId: current.runId } : {})
  });
};
for (const action of ["submit", "reject", "approve", "archive"]) {
  el(action).onclick = () => {
    const { threadId, revision, archived } = current;
    if (action === "archive") return void perform("/archive", { threadId, revision, archived: !archived });
    const body = { threadId, revision, action };
    if (action === "submit") {
      body.draft = el("draft").value.trim();
      if (!body.draft) return message("Enter a reply before submitting.", true);
    }
    void perform("/decision", body);
  };
}

async function login(value, pending) {
  if (busy) return;
  busy = true;
  controls();
  message("Signing in…");
  try {
    if (sso && typeof value === "string") return await begin(value);
    client = new Workspace(sso ? await finish(value, pending) : value);
    const next = await client.read();
    apply(next, next.items.find(item => next.role === "author" ? !item.archived : item.status === "pending")?.threadId);
    message("");
  } catch {
    await signOut(false, "Couldn’t sign in. Check your access and try again.");
  } finally {
    busy = false;
    controls();
    if (state) focusView();
  }
}

el("signin").onsubmit = event => {
  event.preventDefault();
  const value = el("key").value.trim();
  el("key").value = "";
  void login(value);
};
el("retry").onclick = () => location.reload();
async function initialize() {
  try {
    const pending = sessionStorage.getItem("workspaceLogin");
    sessionStorage.removeItem("workspaceLogin");
    sso = await loginMode();
    if (sso) {
      el("key").type = "text";
      el("access").textContent = "Lab account (for example, red.alice)";
      el("login").textContent = "Continue with SSO";
    }
    el("signin").hidden = false;
    message(sso ? "" : "Use the key from your local launcher.");
    if (sso && callback) await login(callback, pending);
  } catch {
    message("Couldn’t check sign-in options. Check the launcher and retry.", true);
    el("retry").hidden = false;
  }
}
void initialize();
