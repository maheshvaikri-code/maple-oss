// Bindings live on the saved project version, separate from portable graph JSON.
function element(tag, text = "", className = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = className;
  return item;
}

function button(label, action, style) {
  const control = element("button", label, style);
  control.type = "button";
  control.onclick = action;
  return control;
}

function select(box, name, choices, initial) {
  const label = element("label", name);
  const control = element("select");
  for (const [value, text] of choices) control.add(new Option(text, value));
  if (initial != null) control.value = initial;
  label.append(control);
  box.append(label);
  return control;
}

const defaults = { string: "synthetic", number: 1, integer: 1, boolean: false };

function fixed(box, key, type, routes, initial) {
  const label = "Write " + key + " · " + type;
  if (routes || type === "boolean") {
    const options = routes ? Object.keys(routes) : ["false", "true"];
    const input = select(
      box,
      label,
      options.map((v) => [v, v]),
      initial,
    );
    return () => (type === "boolean" ? input.value === "true" : input.value);
  }
  const wrap = element("label", label);
  const input = element("input");
  input.type = type === "string" ? "text" : "number";
  input.step = type === "integer" ? "1" : "any";
  input.required = type !== "string";
  input.value = initial ?? defaults[type];
  wrap.append(input);
  box.append(wrap);
  return () => {
    if (
      !input.reportValidity() ||
      (type === "integer" && !Number.isSafeInteger(input.valueAsNumber))
    )
      throw Error("Check the value for " + key + ".");
    return type === "string" ? input.value : input.valueAsNumber;
  };
}

function buildBindings(host, doc, selected, data) {
  const { nodes, state } = doc.graph;
  const names = Object.keys(nodes).filter(
    (name) =>
      !doc.effects.includes(name) &&
      nodes[name].writes?.length &&
      !nodes[name].fork,
  );
  if (!names.length) {
    host.append(
      element(
        "p",
        "Add a task that writes a field without effects to bind a component.",
      ),
    );
    return () => ({});
  }
  const fields = (type) =>
    Object.keys(state)
      .filter((key) => state[key] === type)
      .map((key) => [key, key]);
  const task = select(
    host,
    "Task",
    names.map((name) => [name, name]),
    names.includes(selected) ? selected : names[0],
  );
  const panels = new Map();
  function showTask() {
    const name = task.value;
    for (const [key, panel] of panels) panel.box.hidden = key !== name;
    if (panels.has(name)) return;
    const node = nodes[name],
      writes = node.writes;
    const saved = Object.hasOwn(data.bindings ?? {}, name)
      ? data.bindings[name]
      : undefined;
    const box = element("div");
    host.append(box);
    const options = [
      ["default", "Worker defaults"],
      ["fixed", "Fixed values"],
    ];
    if (node.next || node.select) options.push(["map", "Map state fields"]);
    if (node.next && writes.length === 1 && state[writes[0]] === "string")
      options.push(["agent", "Project agent"]);
    const kind = select(box, "Component", options, saved?.kind);
    const form = element("div");
    box.append(form);
    const panel = { box, read: () => null };
    panels.set(name, panel);
    function configure() {
      form.replaceChildren();
      panel.read = () => null;
      if (kind.value === "default") {
        form.append(element("small", "Default writes · " + writes.join(", ")));
      } else if (kind.value === "fixed") {
        const reads = writes.map((key) =>
          fixed(
            form,
            key,
            state[key],
            node.select === key ? node.routes : null,
            saved?.values?.[key],
          ),
        );
        panel.read = () => ({
          kind: "fixed",
          values: Object.fromEntries(writes.map((key, i) => [key, reads[i]()])),
        });
      } else if (kind.value === "map") {
        const inputs = writes.map((key) =>
          select(
            form,
            "Source for " + key + " · " + state[key],
            fields(state[key]),
            saved?.fields?.[key],
          ),
        );
        form.append(
          element(
            "small",
            "Each source must exist on every path to this task.",
          ),
        );
        panel.read = () => ({
          kind: "map",
          fields: Object.fromEntries(
            writes.map((key, i) => [key, inputs[i].value]),
          ),
        });
      } else {
        const agents = data.agents;
        const index = agents.findIndex(
          (agent) =>
            agent.id === saved?.id &&
            agent.version === saved?.version &&
            agent.fingerprint === saved?.fingerprint,
        );
        const choose = select(
          form,
          "Agent revision",
          agents.map((agent, i) => [i, agent.name + " · v" + agent.version]),
          saved?.kind === "agent" ? index : 0,
        );
        const details = element("div");
        form.append(details);
        function describe() {
          const agent = agents[choose.selectedIndex];
          details.replaceChildren();
          if (!agent) {
            details.append(
              element(
                "p",
                "Choose an active revision or create one in Agents.",
              ),
            );
            panel.read = () => {
              throw Error("Choose an active agent for " + name + ".");
            };
            return;
          }
          const {
            id,
            version,
            fingerprint,
            model,
            tool,
            knowledge,
            memory,
            guardrail,
            pattern,
            skill,
          } = agent;
          details.append(
            element(
              "p",
              [
                pattern,
                model,
                skill,
                "tool " + tool,
                "guide " + knowledge,
                "memory " + memory,
                guardrail,
              ].join(" · "),
            ),
          );
          const topic = select(
            details,
            "Topic field",
            fields("string"),
            saved?.topic,
          );
          const prior =
            memory === "session" &&
            select(
              details,
              "Previous topic",
              [["", "No history"], ...fields("string")],
              saved?.memory,
            );
          details.append(
            element(
              "small",
              "Answer writes to " + writes[0] + ". Offline turns only.",
            ),
          );
          panel.read = () => ({
            kind: "agent",
            id,
            version,
            fingerprint,
            topic: topic.value,
            memory: prior ? prior.value : "",
          });
        }
        choose.onchange = describe;
        describe();
      }
    }
    kind.onchange = configure;
    configure();
  }
  task.onchange = showTask;
  showTask();
  return () => {
    const bindings = new Map(Object.entries(data.bindings ?? {}));
    for (const [name, panel] of panels) {
      const row = panel.read();
      if (row) bindings.set(name, row);
      else bindings.delete(name);
    }
    return Object.fromEntries(bindings);
  };
}

function evidence(box, report) {
  box.replaceChildren();
  if (!report) {
    box.append(element("p", "No suite recorded for this version."));
    return;
  }
  box.append(
    element(
      "strong",
      (report.passed ? "Passed" : "Failed") +
        " · " +
        report.covered.length +
        " of " +
        report.total +
        " tasks covered",
    ),
  );
  if (report.uncovered.length)
    box.append(
      element("p", "Untested bindings · " + report.uncovered.join(", ")),
    );
  for (const row of report.bindings)
    box.append(
      element(
        "p",
        row.node + " · " + (row.id ? row.id + " v" + row.version : row.kind),
      ),
    );
  report.results.forEach((row, index) => {
    const detail = element("details");
    detail.append(
      element(
        "summary",
        "Case " +
          (index + 1) +
          " · " +
          (row.passed ? "passed" : "failed") +
          (row.missed.length ? " · check " + row.missed.join(", ") : ""),
      ),
      element("p", row.status + " · " + row.covered.join(", ")),
      element("p", "Edges · " + (row.edges.join(", ") || "None")),
    );
    box.append(detail);
  });
  box.append(element("small", "Evidence · " + report.digest));
}

export function mountComponents({
  root,
  api,
  readOnly,
  getDocument,
  selection,
  version,
}) {
  const trigger = button("Components", open);
  const dialog = element("dialog");
  dialog.setAttribute("aria-label", "Components and tests");
  trigger.setAttribute("aria-haspopup", "dialog");
  root.getElementById("simulate").after(trigger);
  root.append(dialog);
  let generation = 0;
  dialog.onclose = () => {
    if (!dialog.open) {
      generation++;
      trigger.focus();
    }
  };

  async function open() {
    const id = version(),
      doc = getDocument(),
      ticket = ++generation;
    const current = () =>
      dialog.open && generation === ticket && dialog.isConnected;
    const heading = element("div", "", "row");
    const close = button("Close", () => dialog.close());
    heading.append(element("h2", "Components and tests"), close);
    const status = element(
      "output",
      id
        ? "Loading v" + id + "…"
        : "Save a version before configuring components.",
    );
    const error = element("div");
    error.setAttribute("role", "alert");
    dialog.replaceChildren(heading, status, error);
    if (!dialog.open) dialog.showModal();
    close.focus();
    if (!id) return;
    const call = async (op, fields = {}) => {
      const reply = await api("graph-lifecycle", {
        op,
        version: id,
        ...fields,
      }).catch(() => {
        throw Error(
          "Could not reach the project. Check the connection and retry.",
        );
      });
      if (reply.error) throw Error(reply.error);
      return reply;
    };
    let data;
    try {
      data = await call("component-list");
    } catch (failure) {
      if (!current()) return;
      status.textContent = "";
      error.textContent = failure.message;
      dialog.append(button("Retry", open));
      return;
    }
    if (!current()) return;
    status.textContent = doc.graph.name + " · v" + id + " · Offline";
    const report = element("section");
    report.tabIndex = -1;
    evidence(report, data.evidence);
    if (readOnly) {
      dialog.append(report);
      return;
    }
    const form = element("fieldset");
    form.append(element("legend", "Task bindings"));
    const read = buildBindings(form, doc, selection(), data);
    const graph = doc.graph;
    const inputs = Object.fromEntries(
      graph.inputs.map((key) => [key, defaults[graph.state[key]]]),
    );
    const key = graph.inputs[0] ?? Object.keys(graph.state)[0];
    const cases = element("label", "Test cases · JSON");
    const editor = element("textarea");
    editor.rows = 7;
    editor.spellcheck = false;
    editor.value = JSON.stringify(
      data.suite ?? [
        { inputs, expect: { [key]: defaults[graph.state[key]] }, contains: {} },
      ],
      null,
      2,
    );
    cases.append(editor);
    const run = button("Save and test", submit, "primary");
    const result = element("output");
    const feedback = element("div");
    feedback.setAttribute("role", "alert");
    feedback.tabIndex = -1;
    dialog.append(
      form,
      cases,
      element(
        "small",
        "Use expect for exact values and contains for text. Up to eight cases, one project unit each. Reviews are simulated. After proposing, save a new version to change bindings.",
      ),
      run,
      result,
      feedback,
      report,
    );
    const dirty = () => {
      result.textContent =
        "Draft changed. Results below reflect the last saved suite.";
    };
    form.oninput = editor.oninput = dirty;
    async function submit() {
      feedback.textContent = result.textContent = "";
      run.disabled = true;
      try {
        if (version() !== id)
          throw Error("Version changed. Reopen components.");
        const bindings = read();
        const suite = JSON.parse(editor.value);
        form.disabled = editor.disabled = true;
        result.textContent = "Running the suite…";
        const next = await call("component-test", {
          revision: data.revision,
          bindings,
          suite,
        });
        if (!current()) return;
        data = next;
        result.textContent = "Saved suite " + data.revision + " · v" + id;
        evidence(report, data.evidence);
        report.focus();
      } catch (failure) {
        if (!current()) return;
        result.textContent = "";
        feedback.textContent =
          failure instanceof SyntaxError
            ? "Check the test case JSON and retry."
            : failure.message;
        feedback.focus();
      } finally {
        run.disabled = form.disabled = editor.disabled = false;
      }
    }
  }
}
