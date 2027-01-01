// Project versions are immutable. The editor's base revision stays pinned even
// when the user browses another workflow or refreshes the library.
function node(tag, text = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}
function row(...children) {
  const el = node("div", "", "wp-row");
  el.append(...children);
  return el;
}
function button(title, fn, cls) {
  const el = node("button", title, cls);
  el.type = "button";
  el.onclick = fn;
  return el;
}
function disclosure(title, open = false) {
  const el = node("details");
  el.append(node("summary", title));
  el.open = open;
  return el;
}
function input(value = "", limit = 128) {
  const el = node("input");
  el.autocomplete = "off";
  el.maxLength = limit;
  el.value = value;
  return el;
}
function field(title, control, suffix = "") {
  const label = node("label", title);
  if (suffix) control.setAttribute("aria-label", title + " for " + suffix);
  label.append(control);
  return label;
}
function select(options, current, change) {
  const el = node("select");
  for (const value of options) el.add(new Option(value, value));
  el.value = current;
  el.onchange = () => change(el.value);
  return el;
}
function valueOf(control, type, notice) {
  if (type === "string") return control.value;
  if (
    !/^-?\d+$/.test(control.value.trim()) ||
    Math.abs(Number(control.value)) > 1000000
  ) {
    notice("Enter a whole number between −1000000 and 1000000.", true);
    control.focus();
    return;
  }
  return Number(control.value);
}
function identity(name, source) {
  return {
    name,
    source,
    handler: "identity",
    group: "",
    when: "",
    retries: 0,
    timeout: 100,
    onError: "stop",
  };
}
function starter(draft) {
  return {
    name: draft.name,
    inputType: "string",
    outputType: "string",
    output: draft.steps.at(-1) || "",
    trigger: "manual",
    event: "invoice",
    interval: 60,
    steps: draft.steps.map((name, i) =>
      identity(name, i ? draft.steps[i - 1] : "input"),
    ),
  };
}
// A name is editable, even temporarily blank or duplicated. Bind to editor
// rows and materialize names only when the configuration is displayed or sent.
function bindings(editor, plan) {
  const settings = new WeakMap();
  const sources = new WeakMap();
  let output;
  function capture() {
    const keys = editor.keys();
    const refs = new Map(plan.steps.map((s, i) => [s.name, keys[i]]));
    plan.steps.forEach((step, i) => {
      settings.set(keys[i], step);
      if (step.source)
        sources.set(
          step,
          step.source === "input" ? null : refs.get(step.source),
        );
    });
    if (plan.output) output = refs.get(plan.output);
  }
  capture();
  return {
    capture,
    align(draft) {
      const keys = editor.keys();
      const names = new Map(keys.map((key, i) => [key, draft.steps[i]]));
      plan.name = draft.name;
      plan.steps = keys.map((key, i) => {
        if (!settings.has(key)) {
          const added = identity(draft.steps[i], "input");
          settings.set(key, added);
          sources.set(added, keys[i - 1] || null);
        }
        const step = settings.get(key);
        step.name = draft.steps[i];
        const source = sources.get(step);
        step.source = source === null ? "input" : (names.get(source) ?? "");
        return step;
      });
      plan.output = names.get(output) ?? "";
    },
  };
}
function trace(result, title) {
  const el = disclosure(
    title +
      " · " +
      result.status +
      " · output " +
      JSON.stringify(result.output),
    true,
  );
  el.className = "wp-trace";
  const list = node("ol");
  for (const step of result.trace) {
    const line = node("li");
    line.append(
      node("strong", step.step),
      node("span", step.handler),
      node("span", "Attempt " + step.attempt),
      node("span", step.status),
      node("code", JSON.stringify(step.output ?? null)),
    );
    if (step.error) line.append(node("span", step.error));
    list.append(line);
  }
  el.append(list);
  return el;
}
function configure(container, plan, changed) {
  function setting(title, target, key, choices, suffix) {
    const value = target[key];
    const update = (next) => {
      target[key] = next;
      changed();
      if (key === "trigger") {
        if (
          next !== "event" &&
          !/^[A-Za-z][A-Za-z0-9_]{0,62}$/.test(plan.event)
        )
          plan.event = "invoice";
        if (
          next !== "schedule" &&
          !(
            Number.isInteger(plan.interval) &&
            plan.interval >= 1 &&
            plan.interval <= 86400
          )
        )
          plan.interval = 60;
        configure(container, plan, changed);
        container.querySelector("[data-trigger]").focus();
      }
    };
    let control;
    if (choices && Array.isArray(choices)) {
      control = select(choices, value, update);
      if (!choices.includes(value)) {
        control.add(new Option("Remap · " + value, value));
        control.value = value;
      }
    } else {
      control = input(value, key === "when" ? 128 : 63);
      if (choices) {
        control.type = "number";
        control.min = choices.min;
        control.max = choices.max;
        control.required = true;
      }
      control.oninput = () =>
        update(choices ? control.valueAsNumber : control.value);
    }
    if (key === "trigger") control.dataset.trigger = "";
    return field(title, control, suffix);
  }
  const names = plan.steps.map((s) => s.name);
  const types = ["string", "integer"];
  const setup = row(
    setting("Input type", plan, "inputType", types),
    setting("Output type", plan, "outputType", types),
    setting("Output step", plan, "output", names),
    setting("Trigger", plan, "trigger", ["manual", "event", "schedule"]),
  );
  if (plan.trigger === "event")
    setup.append(setting("Event name", plan, "event"));
  if (plan.trigger === "schedule")
    setup.append(
      setting("Interval (s)", plan, "interval", { min: 1, max: 86400 }),
    );
  container.replaceChildren(
    setup,
    node(
      "small",
      "Use unique names starting with a letter. Keep parallel steps together in the same named group and read only from earlier groups. Leave the condition blank to always run.",
    ),
  );
  const handlers = [
    "identity",
    "uppercase",
    "length",
    "double",
    "agent-triage",
    "flaky",
    "slow",
    "fail",
  ];
  plan.steps.forEach((step, i) => {
    const name = step.name || "Step " + (i + 1);
    const block = node("fieldset");
    block.append(node("legend", name));
    const item = (title, key, choices) =>
      setting(title, step, key, choices, name);
    const fields = row(
      item("Handler", "handler", handlers),
      item("Source", "source", ["input", ...names.slice(0, i)]),
      item("Parallel group", "group"),
      item("If source equals", "when"),
      item("Retries", "retries", { min: 0, max: 3 }),
      item("Timeout (ms)", "timeout", { min: 1, max: 5000 }),
      item("On error", "onError", ["stop", "continue"]),
    );
    fields.classList.add("wp-fields");
    block.append(fields);
    container.append(block);
  });
}
function description(version) {
  const { plan, draft, at } = version;
  const box = disclosure(
    "Inspect saved version · " + new Date(at).toLocaleString(),
  );
  box.append(node("p", draft.name + " · " + draft.steps.join(" → ")));
  if (!plan)
    box.append(
      node(
        "small",
        "Draft only. Configure steps and save a new version to request deployment.",
      ),
    );
  else {
    const trigger =
      plan.trigger === "schedule"
        ? "every " + plan.interval + " s"
        : plan.trigger === "event"
          ? "event " + plan.event
          : "manual";
    box.append(
      node(
        "p",
        plan.inputType +
          " input → " +
          plan.output +
          " (" +
          plan.outputType +
          ") · " +
          trigger,
      ),
    );
    for (const step of plan.steps) {
      const line = row(
        node("strong", step.name),
        node("code", step.handler + "(" + step.source + ")"),
      );
      if (step.group) line.append(node("span", "Parallel · " + step.group));
      if (step.when)
        line.append(node("span", "If equal to " + JSON.stringify(step.when)));
      line.append(
        node(
          "span",
          step.retries +
            " retries · " +
            step.timeout +
            " ms · " +
            step.onError +
            " on error",
        ),
      );
      box.append(line);
    }
  }
  return box;
}

export function mountWorkflowProject(host, request, editor) {
  host.classList.add("workflow-project");
  const controls = node("fieldset");
  const message = node("div");
  message.setAttribute("role", "status");
  message.tabIndex = -1;
  const scope = node("small");
  const title = row(
    node("h2", editor ? "Project workflows" : "Deployment review"),
    scope,
    button("Refresh library", () => send({ action: "list" })),
  );
  const library = disclosure("Project library", !editor);
  const browser = node("div");
  library.append(browser);
  const history = disclosure("Run history");
  const evidence = node("div");
  history.append(evidence);
  const audit = disclosure("Release activity");
  const log = node("div");
  audit.append(log);
  const result = node("div");
  const label = input(editor?.snapshot().name || "", 63);
  const test = input("example");
  const config = node("div");
  const settings = node("div");
  const preview = node("div");
  const current = node("small");
  const save = button("Save to project", () => saveDraft(false), "primary");
  const saveAs = button("Save as", () => saveDraft(true));
  let links;
  function editable() {
    const names = editor.snapshot().steps;
    return (
      names.length > 0 &&
      !names.includes("input") &&
      !names.includes("") &&
      new Set(names).size === names.length
    );
  }
  function drawPlan(fresh = false) {
    if (fresh) links = bindings(editor, plan);
    if (!editable()) {
      settings.replaceChildren(
        node(
          "p",
          "Give each step a unique name other than input to continue configuring.",
        ),
      );
      return;
    }
    configure(settings, plan, () => {
      links.capture();
      changed();
    });
  }
  const toggle = button("Configure steps", () => {
    if (!plan) {
      if (!editable())
        return notice("Give each step a unique name other than input.", true);
      plan = starter(editor.snapshot());
      drawPlan(true);
      changed();
    }
    config.hidden = !config.hidden;
    reflect();
  });
  let snapshot,
    base,
    plan,
    selected,
    version,
    edit = 0;
  function notice(text, failed = false) {
    message.setAttribute("role", failed ? "alert" : "status");
    message.textContent = text;
    if (failed) message.focus();
  }
  function reflect() {
    const renamed = base && label.value.trim() !== base.label;
    save.disabled = Boolean(renamed);
    saveAs.hidden = !base;
    saveAs.disabled = !renamed;
    toggle.textContent = !plan
      ? "Configure steps"
      : config.hidden
        ? "Show configuration"
        : "Hide configuration";
    toggle.setAttribute("aria-expanded", String(!config.hidden));
    current.textContent =
      (base
        ? "Editing " + base.label + " · v" + base.version
        : "New workflow") +
      (plan ? " · Configured" : " · Draft only") +
      (host.hasAttribute("data-dirty") ? " · Unsaved changes" : "");
  }
  function changed() {
    edit++;
    host.setAttribute("data-dirty", "");
    preview.replaceChildren();
    reflect();
  }
  function bind(item, number) {
    base = {
      id: item.id,
      revision: item.revision,
      label: item.label,
      version: number,
    };
    label.value = item.label;
    editor.markSaved();
    host.removeAttribute("data-dirty");
    reflect();
  }
  function openVersion(item, number) {
    if (
      (editor.dirty() || host.hasAttribute("data-dirty")) &&
      !confirm(
        "Replace unsaved steps and configuration with " +
          item.label +
          " v" +
          number +
          "?",
      )
    )
      return;
    const saved = item.versions[number - 1];
    plan = null;
    editor.replace(saved.draft);
    plan = structuredClone(saved.plan);
    config.hidden = true;
    settings.replaceChildren();
    if (plan) drawPlan(true);
    preview.replaceChildren();
    bind(item, number);
    notice(
      "Opened " +
        item.label +
        " v" +
        number +
        ". Saving creates a new version.",
    );
    toggle.focus();
  }
  function appendSteps(saved) {
    const draft = editor.snapshot();
    const steps = saved.draft.steps;
    if (draft.steps.length + steps.length > 64)
      return notice("A workflow can contain at most 64 steps.", true);
    if (steps.some((name) => draft.steps.includes(name)))
      return notice(
        "Rename overlapping steps in the editor before appending.",
        true,
      );
    const merged = plan || (saved.plan && starter(draft));
    editor.append({ ...draft, steps: [...draft.steps, ...steps] });
    if (merged) {
      if (!plan) plan = starter(editor.snapshot());
      if (saved.plan) {
        plan.steps.splice(
          draft.steps.length,
          steps.length,
          ...structuredClone(saved.plan.steps),
        );
        plan.output = saved.plan.output;
        plan.outputType = saved.plan.outputType;
      }
      drawPlan(true);
      config.hidden = false;
    }
    changed();
    notice(
      "Appended " +
        steps.length +
        " steps. Check sources and output before saving.",
    );
  }
  function saveDraft(copy) {
    const creating = !base || copy;
    const draft = editor.snapshot();
    const name = label.value.trim();
    if (!/^[A-Za-z][A-Za-z0-9_]{0,62}$/.test(name)) {
      notice(
        "Start the project label with a letter. Use letters, numbers and underscores.",
        true,
      );
      label.focus();
      return;
    }
    const revision = creating ? 0 : base.revision;
    const id = creating ? "" : base.id;
    const ticket = edit;
    send(
      {
        action: "save",
        id,
        revision,
        label: name,
        draft,
        plan: structuredClone(plan || null),
      },
      (data) => {
        const item = data.items.find((i) => i.label === name);
        selected = item.id;
        version = item.versions.length;
        library.open = true;
        if (ticket === edit) bind(item, version);
        else if (host.hasAttribute("data-dirty")) {
          base = { id: item.id, revision: item.revision, label: name, version };
          reflect();
        }
        return (
          "Saved " +
          name +
          " v" +
          version +
          (ticket === edit ? "." : ". Newer edits are still unsaved.")
        );
      },
    );
  }
  function mountAuthor() {
    config.hidden = true;
    label.oninput = changed;
    test.oninput = () => preview.replaceChildren();
    const tryPlan = button("Test plan", () => {
      const ticket = edit;
      preview.replaceChildren();
      const value = valueOf(test, plan.inputType, notice);
      if (value === undefined) return;
      send(
        { action: "preview", plan: structuredClone(plan), value },
        (data) => {
          if (ticket !== edit) return "Plan changed. Test again.";
          preview.append(trace(data.result, "Test"));
          return "Test " + data.result.status + ".";
        },
      );
    });
    const remove = button("Remove configuration", () => {
      if (
        !confirm(
          "Remove handlers and mappings from this draft? Ordered steps will stay.",
        )
      )
        return;
      plan = null;
      config.hidden = true;
      settings.replaceChildren();
      changed();
      toggle.focus();
    });
    config.append(
      settings,
      node(
        "small",
        "Handlers use synthetic data. Slow takes 500 ms. Flaky fails on the first attempt. Agent triage flags “urgent” or numbers of 100 and above.",
      ),
      row(field("Test input", test), tryPlan, remove),
      preview,
    );
    controls.append(
      row(field("Project label", label), save, saveAs, toggle, current),
      config,
    );
    editor.subscribe((reason) => {
      if (reason === "reset") {
        edit++;
        plan = base = null;
        config.hidden = true;
        label.value = editor.snapshot().name;
        host.removeAttribute("data-dirty");
        settings.replaceChildren();
        preview.replaceChildren();
        notice("");
        reflect();
        return;
      }
      if (!plan && !base) {
        edit++;
        return;
      }
      if (plan) {
        links.align(editor.snapshot());
        drawPlan();
      }
      changed();
    });
    reflect();
  }
  function release(item, saved) {
    const panel = node("div");
    const target = { id: item.id, revision: item.revision };
    const state = [
      item.archived
        ? "Archived"
        : item.active
          ? "Active · v" + item.active
          : "Inactive",
    ];
    if (item.pending) state.push("In review · v" + item.pending);
    panel.append(node("strong", state.join("   /   ")));
    const details = description(saved);
    details.open = !editor;
    panel.append(details);
    if (!editor) {
      if (item.pending === version) {
        const key = input("", 512);
        key.type = "password";
        const decide = (approve) => {
          const secret = key.value;
          key.value = "";
          send({ action: "decide", ...target, approve, key: secret });
        };
        panel.append(
          row(
            field("Deployment review key", key),
            button("Approve deployment", () => decide(true), "primary"),
            button("Reject deployment", () => decide(false), "danger"),
          ),
        );
      }
      return panel;
    }
    const actions = row(
      button("Open version", () => openVersion(item, version)),
      button("Duplicate", () => {
        let suffix = 1;
        let copy;
        do {
          copy = item.label.slice(0, 54) + "_copy" + suffix++;
        } while (snapshot.items.some((i) => i.label === copy));
        send(
          {
            action: "save",
            id: "",
            revision: 0,
            label: copy,
            draft: saved.draft,
            plan: saved.plan,
          },
          (data) => {
            selected = data.items.find((i) => i.label === copy).id;
            version = 1;
            return "Created " + copy + ". Your editor is unchanged.";
          },
        );
      }),
      button("Append steps", () => appendSteps(saved)),
    );
    if (!item.pending && !item.active) {
      actions.append(
        button(item.archived ? "Unarchive" : "Archive", () =>
          send({
            action: item.archived ? "unarchive" : "archive",
            ...target,
          }),
        ),
      );
    }
    if (
      !item.archived &&
      !item.pending &&
      saved.plan &&
      item.active !== version
    ) {
      actions.append(
        button(
          item.active > version ? "Request rollback" : "Request deployment",
          () => send({ action: "propose", ...target, version }),
        ),
      );
    }
    panel.append(actions);
    if (item.active) {
      const active = item.versions[item.active - 1].plan;
      const value = input(active.inputType === "integer" ? "1" : "example");
      const run = (kind) => {
        const dataValue = valueOf(value, active.inputType, notice);
        if (dataValue === undefined) return;
        send(
          {
            action: "run",
            ...target,
            kind,
            value: dataValue,
            event: kind === "event" ? active.event : "",
            nonce: "r" + crypto.randomUUID().replaceAll("-", ""),
          },
          (data) => {
            const recorded = data.runs[0];
            result.replaceChildren(
              trace(recorded, item.label + " v" + item.active + " · " + kind),
            );
            return "Run " + recorded.status + ".";
          },
        );
      };
      const tools = row(
        field("Run input", value),
        button("Run manually", () => run("manual"), "primary"),
      );
      if (active.trigger === "event")
        tools.append(
          button("Send event", () => run("event")),
          node("small", active.event),
        );
      if (active.trigger === "schedule")
        tools.append(
          button("Run due schedule", () => run("schedule")),
          node("small", "Due " + new Date(item.due * 1000).toLocaleString()),
        );
      if (!item.pending)
        tools.append(
          button(
            "Deactivate",
            () => {
              if (
                confirm(
                  "Deactivate " +
                    item.label +
                    " v" +
                    item.active +
                    "? Reactivation requires review.",
                )
              )
                send({ action: "deactivate", ...target });
            },
            "danger",
          ),
        );
      panel.append(
        node(
          "h3",
          "Run " +
            item.label +
            " v" +
            item.active +
            " · " +
            active.inputType +
            " input",
        ),
        tools,
      );
    }
    return panel;
  }
  function browse() {
    const items = snapshot.items;
    browser.replaceChildren();
    if (!items.length) {
      browser.append(
        node(
          "small",
          editor
            ? "Save a workflow to start its version history."
            : "No deployments submitted for review.",
        ),
      );
      return;
    }
    const item =
      items.find((i) => i.id === selected) ||
      items.find((i) => i.pending) ||
      items[0];
    selected = item.id;
    const versions = item.versions
      .map((v, i) => v && i + 1)
      .filter(Boolean)
      .reverse();
    if (!versions.includes(version)) version = item.pending || versions[0];
    const choice = select(
      items.map((i) => i.id),
      selected,
      (next) => {
        selected = next;
        version = null;
        browse();
        browser.querySelector("select").focus();
      },
    );
    items.forEach(
      (i, index) =>
        (choice.options[index].textContent =
          i.label +
          (i.archived ? " · Archived" : i.pending ? " · In review" : "")),
    );
    const number = select(versions, version, (next) => {
      version = Number(next);
      browse();
      browser.querySelectorAll("select")[1].focus();
    });
    versions.forEach(
      (n, i) =>
        (number.options[i].textContent =
          "v" + n + (item.versions[n - 1].plan ? " · Configured" : " · Draft")),
    );
    browser.append(
      row(field("Saved workflow", choice), field("Version", number)),
      release(item, item.versions[version - 1]),
    );
  }
  function ledger() {
    evidence.replaceChildren();
    if (!snapshot.runs.length)
      evidence.append(node("small", "No runs recorded in this session."));
    for (const run of snapshot.runs) {
      const title =
        run.label +
        " v" +
        run.version +
        " · " +
        run.kind +
        " · " +
        new Date(run.at).toLocaleString();
      const details = trace(run, title);
      details.open = false;
      const replay = button("Replay", () =>
        send({ action: "replay", runId: run.id }, (data) => {
          result.replaceChildren(
            trace(data.result, "Recorded replay · " + title),
          );
          return "Showing recorded evidence. No handlers ran.";
        }),
      );
      evidence.append(details, replay);
    }
    log.replaceChildren();
    if (!snapshot.audit.length)
      log.append(node("small", "No release activity recorded."));
    for (const event of snapshot.audit)
      log.append(
        row(
          node("small", new Date(event.at).toLocaleString()),
          node(
            "strong",
            event.label + (event.version ? " v" + event.version : ""),
          ),
          node("span", event.role + " · " + event.action),
        ),
      );
  }
  async function send(body, success) {
    if (controls.disabled) return;
    const trigger = document.activeElement;
    controls.disabled = true;
    host.toggleAttribute(
      "data-writing",
      !["list", "preview", "replay"].includes(body.action),
    );
    notice(body.action === "list" ? "Loading project workflows…" : "Working…");
    try {
      const data = await request(body);
      if (!host.isConnected) return;
      const initial = !snapshot;
      snapshot = data;
      if (initial && data.items.length) library.open = true;
      if (base && body.id === base.id && body.revision === base.revision) {
        base.revision = data.items.find((i) => i.id === base.id).revision;
      }
      const status = success?.(data);
      scope.textContent = data.persistent
        ? "Definitions saved to private storage"
        : "Definitions last until restart";
      if (body.action !== "run" && body.action !== "replay")
        result.replaceChildren();
      browse();
      ledger();
      const stale =
        base &&
        data.items.find((i) => i.id === base.id)?.revision !== base.revision;
      const updates = {
        list: "",
        propose: "Submitted v" + version + " for review.",
        decide: body.approve ? "Deployment approved." : "Deployment rejected.",
        archive: "Archived.",
        unarchive: "Restored to library.",
        deactivate: "Deployment deactivated.",
      };
      notice(
        (status || updates[body.action] || "") +
          (stale
            ? " The open workflow changed. Open the latest version or change the project label and use Save as."
            : ""),
      );
    } catch (error) {
      notice(
        error.message || "Request failed. Refresh the library and try again.",
        true,
      );
    } finally {
      host.removeAttribute("data-writing");
      controls.disabled = false;
      if (host.isConnected && document.activeElement === document.body)
        (trigger?.isConnected ? trigger : message).focus({
          preventScroll: true,
        });
    }
  }
  if (editor) mountAuthor();
  controls.prepend(title);
  controls.append(library, result, history, audit);
  host.replaceChildren(controls, message);
  send({ action: "list" });
}
