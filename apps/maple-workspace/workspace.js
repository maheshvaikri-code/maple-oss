"use strict";

(() => {
  const el = id => document.getElementById(id);
  const labels = {
    draft: "Draft", pending: "Pending review", completed: "Completed",
    rejected: "Rejected", miss: "No match"
  };
  const edits = new Map();
  const backups = new Map();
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

  function controls() {
    for (const field of document.querySelectorAll("form input, form button, #desk button, #picker, #refresh")) {
      field.disabled = Boolean(active);
    }
    for (const id of ["ask", "submit", "approve", "reject"]) {
      el(id).disabled = Boolean(active) || stale;
    }
    el("draft").disabled = Boolean(active);
  }

  function session() {
    el("entry").hidden = Boolean(role);
    el("desk").hidden = el("logout").hidden = el("refresh").hidden = !role;
    el("role").textContent = role ? (role === "author" ? "Author" : "Reviewer") : "";
  }

  function logout() {
    active?.abort();
    active = undefined;
    key = role = "";
    stale = false;
    items = [];
    current = undefined;
    edits.clear();
    backups.clear();
    for (const field of document.querySelectorAll("input, textarea")) field.value = "";
    for (const id of ["threads", "picker", "count", "stream", "notice", "loginNote",
      "subject", "status", "revision", "source", "receipt", "hint"]) el(id).replaceChildren();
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
      button.onclick = () => select(item.threadId);
      if (item === current) button.setAttribute("aria-current", "true");
      el("threads").append(button);
      const option = new Option(labels[item.status] + " · " + item.question, item.threadId);
      option.selected = item === current;
      el("picker").add(option);
    }
  }

  function renderDetail(item) {
    const editable = role === "author" && ["draft", "rejected"].includes(item.status);
    const review = role === "reviewer" && item.status === "pending";
    el("status").textContent = labels[item.status];
    el("status").dataset.state = item.status;
    el("subject").textContent = item.question;
    el("revision").textContent = "Revision " + item.revision;
    el("miss").hidden = item.status !== "miss";
    el("response").hidden = !el("miss").hidden;
    el("source").textContent = item.source;
    el("unsent").value = backups.get(item.threadId) ?? "";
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

  async function read(controller, decision) {
    const response = await post(decision ? "/decision" : "/state", decision ?? {}, controller);
    const data = await response.json();
    controller.signal.throwIfAborted();
    if (!["author", "reviewer"].includes(data.role) || (role && role !== data.role) ||
        !Array.isArray(data.items) || !data.items.every(item =>
          Object.hasOwn(labels, item.status) && Number.isSafeInteger(item.revision) &&
          ["threadId", "runId", "question", "draft", "source", "receipt"].every(
            field => typeof item[field] === "string"))) throw new Error("Invalid snapshot");
    role = data.role;
    items = data.items;
    // Preserve divergent local wording without replacing the reviewed version.
    for (const item of items) {
      const edit = edits.get(item.threadId);
      if (edit && edit.revision !== item.revision) {
        if (edit.text.trim() && edit.text.trim() !== item.draft) {
          backups.set(item.threadId, edit.text);
        }
        edits.delete(item.threadId);
      }
      if (backups.get(item.threadId)?.trim() === item.draft) backups.delete(item.threadId);
    }
    stale = false;
    session();
  }

  // The local producer emits one JSON data line per SSE frame (ADR 259).
  async function stream(controller, run) {
    const response = await post("/agent", run, controller);
    if (!response.headers.get("content-type")?.startsWith("text/event-stream")) {
      throw new Error("Expected event stream");
    }
    const reader = response.body.pipeThrough(new TextDecoderStream("utf-8", { fatal: true })).getReader();
    let buffer = "";
    let phase = "RUN_STARTED";
    let messageId;
    function consume(frame) {
      if (!frame.startsWith("data:")) throw new Error("Invalid frame");
      const event = JSON.parse(frame.slice(5));
      const matches = event.threadId === run.threadId && event.runId === run.runId;
      if (event.type === "RUN_STARTED" && phase === event.type && matches) {
        phase = "TEXT_MESSAGE_START";
      } else if (event.type === "TEXT_MESSAGE_START" && phase === event.type &&
                 event.role === "assistant" && typeof event.messageId === "string" && event.messageId) {
        messageId = event.messageId;
        phase = "TEXT_MESSAGE_CONTENT";
      } else if (event.type === "TEXT_MESSAGE_CONTENT" && phase === event.type &&
                 event.messageId === messageId && typeof event.delta === "string" && event.delta) {
        el("stream").textContent += event.delta;
      } else if (event.type === "TEXT_MESSAGE_END" && phase === "TEXT_MESSAGE_CONTENT" &&
                 event.messageId === messageId && el("stream").textContent) {
        phase = "RUN_FINISHED";
      } else if (event.type === "RUN_FINISHED" && phase === event.type && matches) {
        phase = "done";
      } else throw new Error("Unexpected event");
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
    select(id, false);
    if (action === "ask" && current) el("question").value = "";
  }

  async function perform(action, body) {
    if (active || (stale && action !== "refresh")) return;
    const controller = new AbortController();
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
        notice(error.status === 429 ? "This workspace has reached its 50-question limit."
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
  el("prompt").onsubmit = event => {
    event.preventDefault();
    const content = el("question").value.trim();
    if (!content) return notice("Enter a customer question.", true);
    void perform("ask", {
      protocolVersion: "1.0", threadId: crypto.randomUUID(), runId: crypto.randomUUID(),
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
