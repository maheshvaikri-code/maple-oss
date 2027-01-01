function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function button(label, fn, cls) {
  const el = node("button", label, cls);
  el.type = "button";
  el.onclick = fn;
  return el;
}

export function mountProject({
  root,
  api,
  getDocument,
  edit,
  version,
  base,
  readOnly,
  reloadVersion,
}) {
  const host = root.host;
  const modal = node("dialog");
  modal.id = "graph-home";
  modal.setAttribute("aria-label", "Project history");
  const trigger = button("Project history", open);
  root.getElementById("versions").after(trigger);
  const backup = node("small");
  backup.id = "graph-backup";
  backup.setAttribute("role", "status");
  root.getElementById("graph-meter").after(backup);
  root.append(modal);
  const call = async (op, fields = {}) => {
    if (!host.isConnected) throw Error("Reopen Graph Designer.");
    const result = await api("graph-lifecycle", {
      op: "project-" + op,
      ...fields,
    }).catch(() => {
      throw Error("Connection lost. Reopen history to verify the last change.");
    });
    if (result.error) throw Error(result.error);
    return result;
  };
  let revision,
    timer,
    writing = false,
    pending = null,
    prior = getDocument(),
    serial = 0;
  async function flush() {
    if (!pending || writing || revision === undefined || !host.isConnected)
      return;
    const item = pending;
    pending = null;
    writing = true;
    try {
      const result = await call("draft", { ...item, revision });
      revision = result.revision;
      if (!pending) backup.textContent = "Draft backed up · " + revision;
    } catch (error) {
      revision = undefined;
      backup.textContent = error.message;
    } finally {
      writing = false;
      if (pending) flush();
    }
  }
  if (!readOnly) {
    call("info")
      .then((info) => {
        if (revision === undefined) revision = info.revision;
        if (!pending && info.draft)
          backup.textContent = "Draft available in Project history";
        flush();
      })
      .catch(
        () =>
          (backup.textContent =
            "Draft backup unavailable. Open Project history."),
      );
    host.addEventListener("graph-render", () => {
      const doc = getDocument();
      if (version() || !host.hasAttribute("data-dirty")) {
        pending = null;
        prior = null;
        clearTimeout(timer);
        backup.textContent = "";
        return;
      }
      if (doc === prior) return;
      prior = doc;
      pending = { base: base(), document: structuredClone(doc) };
      backup.textContent =
        revision === undefined
          ? "Check project history before backing up."
          : "Backing up…";
      clearTimeout(timer);
      timer = setTimeout(flush, 450);
    });
  }

  async function open() {
    const ticket = ++serial;
    const top = node("div", "", "row");
    const close = button("Close", () => modal.close());
    top.append(node("h2", "Project history"), close);
    const message = node("p", "Reading project…");
    message.setAttribute("role", "status");
    const content = node("div");
    modal.replaceChildren(top, message, content);
    if (!modal.open) modal.showModal();
    close.focus();
    const active = () => host.isConnected && modal.open && ticket === serial;
    async function work(fn) {
      if (content.inert) return;
      content.inert = true;
      host.setAttribute("data-project-writing", "");
      message.setAttribute("role", "status");
      message.textContent = "Working…";
      try {
        await fn();
      } catch (err) {
        if (active()) {
          message.setAttribute("role", "alert");
          message.textContent = err.message;
        }
      } finally {
        content.inert = false;
        host.removeAttribute("data-project-writing");
      }
    }
    modal.oncancel = (e) => {
      if (content.inert) e.preventDefault();
    };
    close.onclick = () => {
      if (!content.inert) modal.close();
    };
    function section(title) {
      const block = node("section");
      block.append(node("h3", title));
      content.append(block);
      return block;
    }
    let data;
    try {
      data = await call("info");
    } catch (err) {
      if (active()) {
        message.textContent = err.message;
        content.append(button("Retry", open));
      }
      return;
    }
    if (!active()) return;
    const v = version();
    const author = !readOnly;
    message.textContent =
      data.environment +
      " · " +
      (data.persistent ? "Local history" : "Disposable history") +
      " · " +
      (v ? "Saved v" + v : "Unsaved draft");
    content.append(
      node(
        "p",
        data.recover
          ? "Runs are saved locally. After a restart, request a new release review to resume work."
          : "Registered runs expire when the launcher stops.",
      ),
    );
    if (author && data.draft) {
      const block = section("Draft backup " + data.revision);
      const { document: doc, base: savedBase } = data.draft;
      block.append(node("p", doc.graph.name + " · Based on v" + savedBase));
      const repair = node("details");
      const source = node("textarea");
      source.rows = 12;
      source.setAttribute("aria-label", "Draft JSON");
      source.value = JSON.stringify(doc, null, 2);
      repair.append(node("summary", "Inspect or repair draft JSON"), source);
      block.append(repair);
      block.append(
        button("Restore draft", () =>
          work(async () => {
            if (
              host.hasAttribute("data-dirty") &&
              !confirm("Replace the current unsaved draft with this backup?")
            ) {
              message.textContent = "Draft unchanged.";
              return;
            }
            const current = await call("info");
            if (current.revision !== data.revision)
              throw Error("Newer backup available. Reopen history.");
            let restored;
            try {
              restored = JSON.parse(source.value);
            } catch {
              repair.open = true;
              source.focus();
              throw Error("Correct the draft JSON before restoring.");
            }
            const check = await api("graph-designer", {
              op: "validate",
              document: restored,
            });
            if (check.error) {
              repair.open = true;
              throw Error(
                check.error + " Repair the draft JSON and restore again.",
              );
            }
            if (!active()) return;
            revision = current.revision;
            edit(restored, restored.graph.entry);
            modal.close();
          }),
        ),
      );
    }
    if (author && v) {
      const block = section("Version checks");
      block.append(
        button("Rerun saved suite", () =>
          work(async () => {
            const result = await call("retest", { version: v });
            message.textContent = result.evidence.passed
              ? "Saved suite passed."
              : "Suite failed. Inspect Components.";
          }),
        ),
      );
      if (data.environment === "development") {
        const box = section("Development → Staging");
        box.append(
          node(
            "p",
            "Send the approved graph and its test bindings. Staging requires a new review.",
          ),
        );
        box.append(
          button("Send to staging", () =>
            work(async () => {
              const result = await call("publish", { version: v });
              message.textContent = "Ready for staging · " + result.digest;
            }),
          ),
        );
      }
    }
    if (author && data.incoming) {
      const box = section("Incoming development version");
      const { name, version: id, digest } = data.incoming;
      box.append(
        node("p", name + " · v" + id),
        node("code", digest),
        button(
          "Import for review",
          () =>
            work(async () => {
              if (host.hasAttribute("data-dirty"))
                throw Error("Save your draft before importing.");
              const result = await call("import", { digest, base: base() });
              if (!active()) return;
              await reloadVersion(result.version);
              if (result.warning) {
                message.textContent = result.warning;
                return;
              }
              modal.close();
              root.getElementById("status").textContent =
                "Saved v" + result.version;
            }),
          "primary",
        ),
      );
    }
    const notes = section("Review notes");
    const list = node("div");
    function add(note) {
      const line = node("article");
      line.append(
        node("small", note.role + " · v" + note.version),
        node("div", note.text),
      );
      list.prepend(line);
    }
    data.notes.slice().reverse().forEach(add);
    if (v) {
      const label = node("label", "Review note");
      const field = node("input");
      field.maxLength = 500;
      label.append(field);
      notes.append(
        label,
        button("Add note", () =>
          work(async () => {
            const text = field.value.trim();
            await call("note", { text, version: v });
            add({ role: author ? "author" : "reviewer", version: v, text });
            field.value = "";
            message.textContent = "Note added.";
          }),
        ),
      );
    } else notes.append(node("p", "Open a saved version to add a note."));
    notes.append(list);
    const audit = section("Recent activity");
    if (!data.history.length)
      audit.append(node("p", "No recorded decisions yet."));
    for (const row of data.history) {
      const line = node("article");
      line.append(
        node(
          "strong",
          row.action.replaceAll("-", " ") +
            (row.version ? " · v" + row.version : ""),
        ),
        node("div", row.detail),
        node("small", row.role + " · " + new Date(row.at).toLocaleString()),
      );
      audit.append(line);
    }
  }
}
