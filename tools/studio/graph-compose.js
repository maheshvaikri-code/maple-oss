// Inline a pinned component into a detached draft. The server's guarded-plan
// compiler still decides whether the resulting document may enter the editor.
const end = "__end__";
const counters = new Set(["visit_count", "step_count", "retry_count"]);
const union = (a = [], b = []) => [...new Set([...a, ...b])];

function bindings(graph, after) {
  const task = graph.nodes[after];
  if (!Object.hasOwn(graph.nodes, after) || typeof task?.next !== "string")
    throw Error("Choose a sequential task as the insertion point.");
  return union(graph.inputs, task.writes);
}

export function compose(parent, child, after, prefix, mapping) {
  if (
    typeof prefix !== "string" ||
    !/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,61}$/.test(prefix)
  )
    throw Error(
      "Start the prefix with a letter or number. Use letters, digits, dots, underscores and dashes.",
    );
  const result = structuredClone(parent);
  const { graph, policy } = result;
  const source = structuredClone(child);
  const g = source.graph;
  if (source.policy.tenant !== policy.tenant)
    throw Error("The component belongs to another policy tenant.");
  const available = bindings(graph, after);
  const returning = graph.nodes[after].next;
  const inputs = new Set(g.inputs);
  if (
    !mapping ||
    Object.keys(mapping).length !== inputs.size ||
    g.inputs.some(
      (k) =>
        !Object.hasOwn(mapping, k) ||
        !available.includes(mapping[k]) ||
        graph.state[mapping[k]] !== g.state[k] ||
        counters.has(mapping[k]),
    )
  )
    throw Error(
      "Map each component input to a project field of the same type.",
    );
  if (Object.keys(graph.nodes).length + Object.keys(g.nodes).length > 64)
    throw Error("The combined graph exceeds 64 nodes.");
  const scoped = (key) => prefix + "_" + key;
  const field = (k) => (inputs.has(k) ? mapping[k] : scoped(k));
  const destination = (k) => (k === end ? returning : scoped(k));
  function check(key, exists, max = 63) {
    if (exists)
      throw Error(key + " already exists. Choose a different prefix.");
    if (key.length > max)
      throw Error(
        "Use a shorter prefix. " + key + " exceeds " + max + " characters.",
      );
  }
  for (const [key, type] of Object.entries(g.state)) {
    if (inputs.has(key)) continue;
    const name = field(key);
    check(name, Object.hasOwn(graph.state, name) || counters.has(name));
    graph.state[name] = type;
  }
  for (const [name, node] of Object.entries(g.nodes)) {
    const id = scoped(name);
    check(id, Object.hasOwn(graph.nodes, id));
    if (node.writes?.some((k) => inputs.has(k)))
      throw Error(
        "This component writes to an input. Use separate output fields to protect parent state.",
      );
    if (node.writes) node.writes = node.writes.map(field);
    if (node.next) node.next = destination(node.next);
    if (node.fork) {
      node.fork = node.fork.map(scoped);
      node.join = scoped(node.join);
    }
    if (node.routes) {
      node.select = field(node.select);
      for (const label of Object.keys(node.routes))
        node.routes[label] = destination(node.routes[label]);
    }
    graph.nodes[id] = node;
  }
  result.effects.push(...source.effects.map(scoped));
  const entry = scoped(g.entry);
  graph.nodes[after].next = entry;
  // Keep the original edge guard ahead of new work. Rules on component
  // exits now protect the return to the original downstream task.
  if (
    [...policy.rules, ...source.policy.rules].some((r) =>
      counters.has(r.when?.key),
    )
  )
    throw Error(
      "Composition changes runtime counters. Review counter rules separately.",
    );
  for (const r of policy.rules)
    if (r.stage === "edge.traverse" && r.target === after + ":" + returning)
      r.target = after + ":" + entry;
  for (const rule of source.policy.rules) {
    if (!rule.target)
      throw Error(
        "Use a specific target for each component rule before inserting it.",
      );
    rule.id = scoped(rule.id);
    check(
      rule.id,
      policy.rules.some((r) => r.id === rule.id),
      128,
    );
    rule.target = rule.target.split(":").map(destination).join(":");
    if (rule.when) rule.when.key = field(rule.when.key);
    policy.rules.push(rule);
  }
  graph.required_stages = union(graph.required_stages, g.required_stages);
  policy.stages = union(policy.stages, source.policy.stages);
  if (graph.max_steps || g.max_steps)
    graph.max_steps = Math.min(graph.max_steps ?? 100, g.max_steps ?? 100);
  result.positions = {};
  return result;
}

function element(tag, text, id) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (id) item.id = "compose-" + id;
  return item;
}

function choose(container, label, id, options) {
  const field = element("label", label);
  const select = element("select", undefined, id);
  for (const [key, text] of options) select.add(new Option(text, key));
  field.append(select);
  container.append(field);
  return select;
}

export function mountComposer({
  root,
  api,
  getDocument,
  selection,
  edit,
  readOnly,
}) {
  const open = root.getElementById("compose");
  const dialog = root.getElementById("compose-dialog");
  open.hidden = readOnly();
  open.disabled = readOnly();
  open.onclick = async () => {
    if (readOnly() || dialog.open || root.host?.hasAttribute("aria-busy"))
      return;
    const parent = getDocument();
    const graph = parent.graph;
    const heading = element("h2", "Insert saved graph", "title");
    const close = element("button", "Close", "close");
    const top = element("div");
    top.className = "row";
    top.append(heading, close);
    const message = element("p", "", "error");
    message.className = "error";
    message.setAttribute("role", "alert");
    message.tabIndex = -1;
    const status = element("p", "Loading saved versions…");
    status.setAttribute("role", "status");
    const form = element("form");
    dialog.replaceChildren(top, status, message, form);
    dialog.setAttribute("aria-labelledby", heading.id);
    dialog.showModal();
    close.onclick = () => dialog.close();
    const current = () =>
      dialog.open && dialog.isConnected && dialog.contains(form);
    const error = (e) => {
      if (!current()) return;
      status.textContent = "";
      message.textContent =
        e.message || "Could not load the component. Try again.";
      message.focus();
    };
    try {
      const { versions } = await api("list");
      if (!current()) return;
      if (!versions.length) {
        status.textContent =
          "Save a graph version first. You can insert it in the current draft or another graph in this environment.";
        return;
      }
      const tasks = Object.entries(graph.nodes)
        .filter(([, n]) => n.next)
        .map(([name]) => [name, name]);
      if (!tasks.length)
        throw Error("Add a sequential task to the draft first.");
      const version = choose(
        form,
        "Saved version",
        "version",
        versions.map((v) => [v.id, "v" + v.id + " · " + v.name]),
      );
      const after = choose(form, "Insert after", "after", tasks);
      if (tasks.some(([name]) => name === selection()))
        after.value = selection();
      const label = element("label", "Component prefix");
      const prefix = element("input", undefined, "prefix");
      prefix.maxLength = 62;
      prefix.required = true;
      prefix.autocomplete = "off";
      label.append(prefix);
      const fields = element("div");
      const preview = element("p", "", "preview");
      const insert = element("button", "Insert component", "insert");
      insert.className = "primary";
      insert.type = "submit";
      form.append(label, fields, preview, insert);
      let child;
      let pairs = [];
      const summarize = () => {
        const target = graph.nodes[after.value].next;
        const count = (n, label) => n + " " + label + (n === 1 ? "" : "s");
        const path = [
          after.value,
          prefix.value + "_" + child.graph.entry,
          target === end ? "End" : target,
        ];
        const size = count(Object.keys(child.graph.nodes).length, "node");
        const rules = count(child.policy.rules.length, "rule");
        const effects = count(child.effects.length, "effect");
        const limit = Math.min(
          graph.max_steps ?? 100,
          child.graph.max_steps ?? 100,
        );
        preview.textContent =
          path.join(" → ") +
          ". " +
          size +
          ", " +
          rules +
          " and " +
          effects +
          ". Combined step limit " +
          limit +
          ".";
      };
      const mapFields = () => {
        fields.replaceChildren();
        const keys = bindings(graph, after.value);
        pairs = child.graph.inputs.map((key, i) => {
          const type = child.graph.state[key];
          const options = keys
            .filter((k) => graph.state[k] === type && !counters.has(k))
            .map((k) => [k, k]);
          const select = choose(fields, key + " · " + type, "map-" + i, [
            [
              "",
              options.length
                ? "Choose input field"
                : "No matching input or task output",
            ],
            ...options,
          ]);
          if (options.some(([name]) => name === key)) select.value = key;
          select.required = true;
          return [key, select];
        });
        summarize();
      };
      async function load() {
        status.textContent = "Loading version…";
        message.textContent = "";
        insert.disabled = version.disabled = after.disabled = true;
        try {
          const response = await api("get", { version: Number(version.value) });
          if (!current()) return;
          child = response.document;
          const base = "v" + version.value;
          prefix.value = base;
          for (
            let index = 2;
            Object.hasOwn(graph.nodes, prefix.value + "_" + child.graph.entry);
            index++
          )
            prefix.value = base + "_" + index;
          mapFields();
          insert.disabled = after.disabled = false;
          status.textContent =
            "Map each input to a matching field. Inserting copies the saved version and resets the layout. The source stays unchanged.";
        } catch (e) {
          fields.replaceChildren();
          preview.textContent = "";
          error(e);
        } finally {
          version.disabled = false;
        }
      }
      version.onchange = load;
      after.onchange = mapFields;
      prefix.oninput = () => {
        if (child) summarize();
      };
      form.onsubmit = async (event) => {
        event.preventDefault();
        if (form.inert || insert.disabled || readOnly()) return;
        form.inert = close.disabled = true;
        dialog.oncancel = (e) => e.preventDefault();
        message.textContent = "";
        status.textContent = "Validating combined graph…";
        try {
          const mapping = Object.fromEntries(
            pairs.map(([key, select]) => [key, select.value]),
          );
          const next = compose(
            parent,
            child,
            after.value,
            prefix.value,
            mapping,
          );
          const reply = await api("validate", { document: next });
          if (!current()) return;
          if (!reply.valid)
            throw Error(reply.error || "The combined graph failed validation.");
          if (parent !== getDocument() || readOnly())
            throw Error("Draft changed. Reopen the component.");
          edit(next, next.graph.nodes[after.value].next);
          dialog.close();
        } catch (e) {
          error(e);
        } finally {
          form.inert = close.disabled = false;
          dialog.oncancel = null;
        }
      };
      await load();
      if (current() && !insert.disabled) version.focus();
    } catch (e) {
      error(e);
    }
  };
}
