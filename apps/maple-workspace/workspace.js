"use strict";

(() => {
  const el = id => document.getElementById(id);
  const labels = {
    draft: "Draft", pending: "Pending review", completed: "Completed",
    rejected: "Rejected", miss: "No match"
  };
  const maxTurns = 8;
  const edits = new Map();
  const backups = new Map();
  const followups = new Map();
  const syncIntervalMs = 2000;
  let polling;
  let identity = "";
  let metricsRequest;
  let key = "";
  let role = "";
  let items = [];
  let current;
  let active;
  let stale = false;

  el("theme").onclick = () => {
    const dark = document.documentElement.classList.toggle("dark");
    el("logo").src = dark ? "/logo-dark.png" : "/logo-light.png";
    el("theme").setAttribute("aria-pressed", String(dark));
  };

  function notice(text, error = false) {
    const target = el(role ? "notice" : "loginNote");
    target.textContent = text;
    target.classList.toggle("error", error);
  }

  async function loadMode() {
    try {
      const response = await fetch("/mode", {
        credentials: "omit", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(15000)
      });
      if (!response.ok) throw response;
      const { persistent, team } = await response.json();
      if (typeof persistent !== "boolean") throw new Error("Invalid mode");
      el("mode").textContent = team ? "Shared team workspace · Local database." : persistent ? "Saved locally across restarts."
        : "Closing the launcher clears this workspace.";
    } catch {
      el("mode").textContent = "Storage mode unavailable.";
    }
  }
  void loadMode();

  async function loadMetrics() {
    metricsRequest?.abort();
    const controller = new AbortController();
    metricsRequest = controller;
    try {
      const response = await post("/metrics", {}, controller);
      const counts = await response.json();
      controller.signal.throwIfAborted();
      const totals = ["requests", "errors", "lookups"].map(name => {
        const n = counts[name];
        if (!Number.isSafeInteger(n) || n < 0) throw new Error("Invalid count");
        return n + " " + (n === 1 ? name.slice(0, -1) : name);
      });
      el("metrics").textContent = (identity ? "Tenant on this gateway · " : "Session · ") + totals.join(" · ");
    } catch {
      if (!controller.signal.aborted) el("metrics").textContent = "Session counts unavailable. Refresh to retry.";
    }
  }

  function controls() {
    for (const field of document.querySelectorAll("form input, form button, #desk button, #picker, #refresh")) {
      field.disabled = Boolean(active);
    }
    for (const id of ["ask", "continue", "submit", "approve", "reject"]) {
      el(id).disabled = Boolean(active) || stale;
    }
    el("draft").disabled = Boolean(active);
  }

  function session() {
    el("entry").hidden = Boolean(role);
    el("desk").hidden = el("logout").hidden = el("refresh").hidden = !role;
    el("role").textContent = role ? (role === "author" ? "Author" : "Reviewer") + identity : "";
    el("followHint").textContent = identity
      ? "Follow-ups can use earlier questions and replies in this thread."
      : "Each lookup uses only this question. Earlier replies stay in your history.";
    el("reviewHint").textContent = identity
      ? "Submitted replies appear here automatically." : "Refresh after an author submits a reply.";
  }

  function logout() {
    active?.abort();
    metricsRequest?.abort();
    polling?.abort();
    active = undefined;
    key = role = identity = "";
    stale = false;
    items = [];
    current = undefined;
    edits.clear();
    backups.clear();
    followups.clear();
    for (const field of document.querySelectorAll("input, textarea")) field.value = "";
    for (const id of ["threads", "picker", "count", "stream", "sync", "notice", "loginNote",
      "subject", "status", "revision", "source", "receipt", "hint", "metrics", "history"]) el(id).replaceChildren();
    session();
    controls();
    el("key").focus();
  }
  el("logout").onclick = logout;
  window.addEventListener("pagehide", logout);

  function renderList() {
    el("new").hidden = role !== "author";
    el("count").textContent = items.length;
    el("emptyList").hidden = items.length > 0 || role !== "author";
    el("picker").hidden = !items.length;
    el("threads").replaceChildren();
    el("picker").replaceChildren();
    if (!current) el("picker").add(new Option("New question", ""));
    for (const item of items) {
      const button = document.createElement("button");
      const question = document.createElement("span");
      const status = document.createElement("small");
      question.textContent = item.question;
      status.textContent = labels[item.status] + " · Revision " + item.revision;
      button.append(question, status);
      button.value = item.threadId;
      button.onclick = () => select(item.threadId);
      if (item === current) button.setAttribute("aria-current", "true");
      el("threads").append(button);
      const option = new Option(labels[item.status] + " · " + item.question, item.threadId);
      option.selected = item === current;
      el("picker").add(option);
    }
  }

  function renderConversation(item) {
    const author = role === "author";
    const history = author ? item.history ?? [] : [];
    const open = author && ["draft", "miss"].includes(item.status);
    el("limit").hidden = !open || history.length + 1 < maxTurns;
    el("continuation").hidden = !open || history.length + 1 >= maxTurns;
    el("followup").value = followups.get(item.threadId) ?? "";
    el("unsentQuestion").value = el("continuation").hidden ? el("followup").value : "";
    el("held").hidden = !el("unsentQuestion").value;
    el("previous").hidden = !history.length;
    el("history").replaceChildren();
    for (const prior of history) {
      const row = document.createElement("li");
      const question = document.createElement("strong");
      question.textContent = prior.question;
      const answer = document.createElement("p");
      answer.textContent = prior.draft;
      row.append(question, answer);
      if (prior.source) {
        const source = document.createElement("p");
        source.textContent = "Source · " + prior.source;
        row.append(source);
      }
      el("history").append(row);
    }
  }

  function renderDetail(item) {
    renderConversation(item);
    const editable = role === "author" && ["draft", "rejected"].includes(item.status);
    const review = role === "reviewer" && item.status === "pending";
    el("status").textContent = labels[item.status];
    el("status").dataset.state = item.status;
    el("subject").textContent = item.question;
    el("revision").textContent = "Revision " + item.revision;
    el("miss").hidden = item.status !== "miss";
    el("response").hidden = !el("miss").hidden;
    el("source").textContent = item.source;
    el("unsent").value = backups.get(item.threadId)?.join("\n\n") ?? "";
    el("backup").hidden = !el("unsent").value;
    el("draftLabel").textContent = editable ? "Edit reply" : "Reply";
    el("draft").readOnly = !editable;
    const edit = edits.get(item.threadId);
    el("draft").value = editable && edit?.revision === item.revision ? edit.text : item.draft;
    el("submit").hidden = !editable;
    el("approve").hidden = el("reject").hidden = !review;
    el("hint").textContent = editable ? "Edits stay in this tab until you submit for review."
      : review ? "Approval records a local receipt. Rejection returns this reply to the author."
      : item.status === "pending" ? "Waiting for a reviewer."
      : item.status === "rejected" ? "Returned to the author for changes." : "";
    el("receipt").textContent = item.receipt ? "Local receipt · " + item.receipt : "";
  }

  function focusView() {
    if (current) el("subject").focus();
    else if (role === "author") el("question").focus();
    else el("emptyReview").querySelector("h1").focus();
  }

  function select(threadId, focus = true) {
    current = items.find(item => item.threadId === threadId);
    el("compose").hidden = Boolean(current) || role !== "author";
    el("emptyReview").hidden = Boolean(current) || role !== "reviewer";
    el("detail").hidden = !current;
    if (!stale) notice("");
    renderList();
    if (current) renderDetail(current);
    if (focus) focusView();
  }

  el("picker").onchange = event => select(event.target.value);
  el("new").onclick = () => select();
  el("followup").oninput = event => followups.set(current.threadId, event.target.value);
  el("draft").oninput = event => {
    edits.set(current.threadId, { revision: current.revision, text: event.target.value });
  };
  for (const example of el("examples").children) {
    example.onclick = () => {
      el("question").value = example.textContent;
      el("question").focus();
    };
  }

  // Ignore late responses from a previous session, even after a new sign-in.
  async function post(path, body, controller) {
    const response = await fetch(path, {
      method: "POST", credentials: "omit", redirect: "error", cache: "no-store",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + key },
      body: JSON.stringify(body), signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)])
    });
    if (!response.ok) throw response;
    return response;
  }

  function validAnswer(item) {
    return item && ["runId", "question", "draft", "source"].every(field => typeof item[field] === "string");
  }

  async function read(controller, decision) {
    const response = await post(decision ? "/decision" : "/state", decision ?? {}, controller);
    const data = await response.json();
    controller.signal.throwIfAborted();
    if (!["author", "reviewer"].includes(data.role) || (role && role !== data.role) ||
        !Array.isArray(data.items) || !data.items.every(item =>
          Object.hasOwn(labels, item.status) && Number.isSafeInteger(item.revision) &&
          validAnswer(item) && typeof item.threadId === "string" && typeof item.receipt === "string" &&
          (item.history === undefined || (Array.isArray(item.history) && item.history.length < maxTurns &&
            item.history.every(validAnswer))))) throw new Error("Invalid snapshot");
    const team = data.actor !== undefined || data.tenant !== undefined;
    if (team && (!["red", "blue"].includes(data.tenant) ||
        !(data.role === "author" ? ["alice", "bob"] : ["robin"]).includes(data.actor))) {
      throw new Error("Invalid team");
    }
    const nextIdentity = team ? " · " + data.actor + " · " + data.tenant : "";
    if (role && nextIdentity !== identity) throw new Error("Session changed");
    if (controller === polling) {
      if (JSON.stringify(data.items) === JSON.stringify(items)) return false;
      const next = data.items.find(item => item.threadId === current?.threadId);
      if (current && next?.revision !== current.revision &&
          (!next || edits.has(current.threadId) || followups.get(current.threadId) ||
           (current.status === "pending" && next.status === "pending") ||
           ["draft", "followup"].includes(document.activeElement.id))) {
        pauseSync(role === "reviewer" ? "This reply changed. Refresh to review the latest revision."
          : "This reply changed. Refresh to see the latest revision and keep your unsent text.");
        return false;
      }
    }
    identity = nextIdentity;
    role = data.role;
    items = data.items;
    // Preserve divergent local wording without replacing the reviewed version.
    for (const item of items) {
      const edit = edits.get(item.threadId);
      if (edit && edit.revision !== item.revision) {
        if (edit.text.trim() && edit.text.trim() !== item.draft) {
          const prior = backups.get(item.threadId) ?? [];
          if (!prior.includes(edit.text)) backups.set(item.threadId, [edit.text, ...prior]);
        }
        edits.delete(item.threadId);
      }
    }
    stale = false;
    el("sync").textContent = "";
    session();
    return true;
  }

  function pauseSync(message) {
    const focused = document.activeElement;
    stale = true;
    el("sync").textContent = message;
    controls();
    if (focused.disabled) el("refresh").focus();
  }

  async function sync() {
    if (!identity || document.hidden || active || polling || stale) return;
    const controller = new AbortController();
    polling = controller;
    try {
      const changed = await read(controller);
      if (!changed || controller.signal.aborted) return;
      const focused = document.activeElement;
      const thread = el("threads").contains(focused) ? focused.value : undefined;
      const next = items.find(item => item.threadId === current?.threadId);
      if (current && next?.revision === current.revision) {
        current = next;
        renderList();
      } else if (!current && role === "author") {
        renderList();
      } else {
        select(next?.threadId ?? items.find(item => item.status === "pending")?.threadId ??
          items[0]?.threadId, false);
      }
      if (thread) Array.from(el("threads").children).find(b => b.value === thread)?.focus();
      void loadMetrics();
    } catch {
      if (controller.signal.aborted) return;
      pauseSync("Updates paused. Refresh to check the latest revision before continuing.");
    } finally {
      polling = undefined;
    }
  }
  window.setInterval(sync, syncIntervalMs);
  document.addEventListener("visibilitychange", sync);

  // The local producer emits one JSON data line per SSE frame (ADR 260).
  async function stream(controller, run) {
    const response = await post("/turn", run, controller);
    if (!response.headers.get("content-type")?.startsWith("text/event-stream")) {
      throw new Error("Expected event stream");
    }
    const reader = response.body.pipeThrough(new TextDecoderStream("utf-8", { fatal: true })).getReader();
    let buffer = "";
    const toolId = "lookup:" + run.runId;
    const messageId = "assistant:" + run.runId;
    const revision = run.parentRunId ? current.revision + 1 : 1;
    const matches = data => data.threadId === run.threadId && data.runId === run.runId;
    let phase = "RUN_STARTED";
    let source;
    function consume(frame) {
      if (!frame.startsWith("data:")) throw new Error("Invalid frame");
      const event = JSON.parse(frame.slice(5));
      if (phase === "TEXT_MESSAGE_END" && event.type === "TEXT_MESSAGE_CONTENT") phase = event.type;
      if (event.type !== phase) throw new Error("Unexpected event");
      const tool = event.toolCallId === toolId;
      const message = event.messageId === messageId;
      const snapshot = event.snapshot;
      if (phase === "RUN_STARTED" && matches(event) && event.protocolVersion === "1.0" &&
          event.parentRunId === run.parentRunId) {
        phase = "TOOL_CALL_START";
      } else if (phase === "TOOL_CALL_START" && tool && event.toolCallName === "handbook_search") {
        phase = "TOOL_CALL_ARGS";
      } else if (phase === "TOOL_CALL_ARGS" && tool && event.delta === "{}") {
        phase = "TOOL_CALL_END";
      } else if (phase === "TOOL_CALL_END" && tool) {
        phase = "TOOL_CALL_RESULT";
      } else if (phase === "TOOL_CALL_RESULT" && tool && event.messageId === "result:" + run.runId &&
                 event.role === "tool" && typeof event.content === "string") {
        source = event.content;
        notice(source ? "Handbook lookup · " + source : "Handbook lookup · No match");
        phase = "TEXT_MESSAGE_START";
      } else if (phase === "TEXT_MESSAGE_START" && message && event.role === "assistant") {
        phase = "TEXT_MESSAGE_CONTENT";
      } else if (phase === "TEXT_MESSAGE_CONTENT" && message && typeof event.delta === "string" && event.delta) {
        el("stream").textContent += event.delta;
        phase = "TEXT_MESSAGE_END";
      } else if (phase === "TEXT_MESSAGE_END" && message) {
        phase = "STATE_SNAPSHOT";
      } else if (phase === "STATE_SNAPSHOT" && matches(snapshot) && snapshot.source === source &&
                 snapshot.status === (source ? "draft" : "miss") && snapshot.revision === revision) {
        phase = "RUN_FINISHED";
      } else if (phase === "RUN_FINISHED" && matches(event)) {
        phase = "done";
      } else throw new Error("Invalid event");
    }
    try {
      while (true) {
        const { value, done } = await reader.read();
        controller.signal.throwIfAborted();
        if (done) break;
        const frames = (buffer + value).split(/\r?\n\r?\n/);
        buffer = frames.pop();
        frames.forEach(consume);
      }
      if (buffer || phase !== "done") throw new Error("Incomplete stream");
    } finally {
      reader.releaseLock();
    }
  }

  function showSnapshot(action, body) {
    let id = body?.threadId ?? current?.threadId;
    if (action === "login") id = items[0]?.threadId;
    if (role === "reviewer" && ["login", "refresh"].includes(action) && current?.status !== "pending") {
      id = items.find(item => item.status === "pending")?.threadId ?? id;
    }
    if (action === "ask" && items.some(item => item.threadId === id &&
        (item.runId === body.runId || item.history?.some(prior => prior.runId === body.runId)))) {
      if (body.parentRunId) followups.delete(id);
      else el("question").value = "";
    }
    select(id, false);
  }

  async function perform(action, body) {
    if (active || (stale && action !== "refresh")) return;
    const controller = new AbortController();
    polling?.abort();
    active = controller;
    controls();
    const asking = action === "ask";
    el("stream").hidden = !asking;
    el("examples").hidden = asking;
    notice(asking ? "Searching the sample handbook…" : action === "login" ? "Signing in…" :
      action === "refresh" ? "Refreshing…" : "Saving…");
    let focus = false;
    try {
      if (asking) await stream(controller, body);
      await read(controller, action === "decision" ? body : undefined);
      showSnapshot(action, body);
      focus = action !== "refresh";
      if (!focus) notice("Workspace refreshed.");
    } catch (error) {
      if (controller.signal.aborted) return;
      if (!role) {
        key = "";
        notice(error.status === 403 ? "Key not recognized. Check the launcher and try again."
          : "Couldn’t sign in. Check the launcher and try again.", true);
      } else if (error.status === 400 || error.status === 429) {
        notice(error.status === 429 && body?.parentRunId ? "This thread has reached its eight-question limit."
          : error.status === 429 ? "This workspace has reached its 50-thread limit."
          : "Check your text for unsupported characters and try again.", true);
      } else {
        stale = true;
        try {
          if (action === "refresh") throw error;
          await read(controller);
          showSnapshot(action, body);
          notice(error.status === 409 ? "This revision changed. Check the latest version."
            : "Response interrupted. Check the refreshed workspace before continuing.", true);
          focus = true;
        } catch {
          if (!controller.signal.aborted) notice("Couldn’t verify the latest state. Refresh before continuing.", true);
        }
      }
    } finally {
      if (active === controller) {
        active = undefined;
        el("stream").textContent = "";
        el("stream").hidden = true;
        el("examples").hidden = false;
        controls();
        if (role) void loadMetrics();
        if (!role) el("key").focus();
        else if (focus) focusView();
        else if (stale || action === "refresh") el("refresh").focus();
      }
    }
  }

  el("signin").onsubmit = event => {
    event.preventDefault();
    if (active) return;
    key = el("key").value.trim();
    el("key").value = "";
    void perform("login");
  };
  el("refresh").onclick = () => void perform("refresh");
  el("prompt").onsubmit = el("continuation").onsubmit = event => {
    event.preventDefault();
    const follow = event.target === el("continuation");
    const content = el(follow ? "followup" : "question").value.trim();
    if (!content) return notice("Enter a customer question.", true);
    void perform("ask", {
      protocolVersion: "1.0", runId: crypto.randomUUID(),
      threadId: follow ? current.threadId : crypto.randomUUID(),
      ...(follow ? { parentRunId: current.runId } : {}),
      messages: [{ id: crypto.randomUUID(), role: "user", content }],
      state: {}, tools: [], context: [], forwardedProps: {}
    });
  };
  for (const action of ["submit", "approve", "reject"]) {
    el(action).onclick = () => {
      const { threadId, revision } = current;
      const body = { threadId, revision, action };
      if (action === "submit") {
        body.draft = el("draft").value.trim();
        if (!body.draft) return notice("Enter a reply before submitting.", true);
      }
      void perform("decision", body);
    };
  }
})();
