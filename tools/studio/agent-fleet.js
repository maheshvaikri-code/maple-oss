// Definitions and deployments belong to the attached lab, outside the shared draft.
const choices = {
  pattern: ["researcher", "planner", "critic"],
  model: ["concise", "detailed"],
  tool: ["lookup", "inventory", "none"],
  skill: ["summarize", "checklist"],
  knowledge: ["access", "returns", "none"],
  memory: ["session", "off"],
  guardrail: ["citations", "standard"],
};
const title = (word) => word[0].toUpperCase() + word.slice(1);
const cost = (micros) => "$" + (micros / 1e6).toFixed(6);
const current = (agent) => agent.versions.at(-1);
const replicas = (n) => Number(n) + (n === 1 ? " replica" : " replicas");
const view = (page, label, primary = false) =>
  `<button type="button" data-fleet-view="${page}" class="${primary ? "primary" : ""}">${label}</button>`;
const submit = (op, label, disabled = false, value = "", primary = false) =>
  `<button type="submit" data-fleet-action="${op}" value="${value}" class="${primary ? "primary" : ""}" ${disabled ? "disabled" : ""}>${label}</button>`;
const form = (content) => `<form class="mf-row">${content}</form>`;
const count = (label, n = 1, max = 4) =>
  `<label>${label}<input type="number" name="replicas" min="1" max="${max}" value="${n}" required></label>`;
const topic = (label) =>
  `<label class="mf-grow">${label}<input name="topic" value="access" required maxlength="128" autocomplete="off"></label>`;

const outcomes = {
  answer: "Answer",
  refuse: "Refusal",
  missing: "Missing citation",
  input_limit: "Input limit",
  output_limit: "Output limit",
};

export function mountFleet(root, scope, api, esc) {
  const author = scope.role === "author";
  if (!author && scope.role !== "reviewer") {
    root.hidden = true;
    return;
  }
  root.classList.add("panel");
  root.innerHTML = `<div class="head"><div><h2>Managed agents</h2>
    <p>Local lab · MAPLE simulated · Closing the lab clears all versions and deployments.</p></div>
    <div class="mf-row">${view("refresh", "Refresh agents")}<span class="mf-new"></span></div></div>
    <div role="status" tabindex="-1"></div><div class="mf-body"></div>`;
  const find = (selector) => root.querySelector(selector);
  const status = find('[role="status"]'),
    body = find(".mf-body");
  let snapshot,
    selected,
    page = "overview",
    query = "",
    stale = false,
    busy = false;
  const agent = () => snapshot.agents.find((item) => item.id === selected);

  const bytes = (value) => new TextEncoder().encode(value).length;
  const caseCount = (config) =>
    config.builder?.cases?.length ?? config.builder?.caseCount ?? 0;
  const remaining = () =>
    snapshot.limits.paused
      ? 0
      : snapshot.limits.limit -
        Math.max(
          snapshot.limits.used,
          Number(root.parentElement.dataset.used || 0),
        );

  const budgetLabel = (count) =>
    count +
    (count === 1 ? " work unit" : " work units") +
    " required · " +
    remaining() +
    " available";

  function caseRow(test = {}) {
    return `<fieldset class="mf-case">
      <legend>Case</legend>
      <div class="mf-row">
        <label class="mf-grow">Case name<input name="caseName" maxlength="48" required value="${esc(test.name ?? "")}"></label>
        <label class="mf-grow">Topic<input name="caseTopic" maxlength="128" required value="${esc(test.topic ?? "")}"></label>
        <label class="mf-grow">Expected outcome<select name="caseExpect">
          ${Object.entries(outcomes)
            .map(
              ([key, label]) =>
                `<option value="${key}" ${key === test.expect ? "selected" : ""}>${label}</option>`,
            )
            .join("")}
        </select></label>
        <label class="mf-grow">Contains (optional)<input name="caseContains" maxlength="128" value="${esc(test.contains ?? "")}"></label>
        <button type="button" data-fleet-action="remove-case">Remove</button>
      </div>
    </fieldset>`;
  }

  function builderFields(settings = {}) {
    return `<section class="mf-block">
      <h4>Instructions and sources</h4>
      <label>Instructions<textarea rows="2" name="instructions" aria-describedby="mf-instructions">
${esc(settings.instructions ?? "")}</textarea></label>
      <small id="mf-instructions">The simulator adds this text literally before the prompt. <span data-bytes="instructions"></span></small>
      <label>Reference text<textarea rows="3" name="reference" aria-describedby="mf-reference">
${esc(settings.reference ?? "")}</textarea></label>
      <small id="mf-reference">Lookup searches this synthetic text before the selected guide. <span data-bytes="reference"></span></small>
      <div class="mf-issue mf-warn" aria-live="polite"></div>
      </section>
      <section class="mf-block">
      <h4>Response rules</h4>
      <div class="mf-row mf-rules">
        <label class="mf-grow">Refusal terms<textarea rows="2" name="refuse" aria-describedby="mf-terms">${esc((settings.refuse ?? []).join("\n"))}</textarea></label>
        <label>Input bytes<input type="number" name="inputBytes" min="1" max="128" required value="${esc(settings.inputBytes ?? 128)}"></label>
        <label>Output bytes<input type="number" name="outputBytes" min="1" max="4096" required value="${esc(settings.outputBytes ?? 4096)}"></label>
      </div>
      <small id="mf-terms">Up to 8 terms, one per line, 64 bytes each. A match anywhere in the topic refuses the request, regardless of case.</small>
      </section>
      <section class="mf-block">
        <div class="mf-row"><h4 class="mf-grow mf-test-heading" tabindex="-1">Test cases</h4>
        <button type="button" data-fleet-action="sample">Load sample cases</button></div>
        <small>Reviewers see case names. A suite needs at least one answer. Output checks ignore case.</small>
        <div class="mf-cases">${(settings.cases ?? []).map(caseRow).join("")}</div>
        <div class="mf-row"><button type="button" data-fleet-action="add-case">Add case</button>
          <span class="mf-count"></span></div>
        <div class="mf-prompt"><strong>Rendered prompt</strong> <span class="mf-source"></span>
          <div class="mf-text"></div></div>
        <div class="mf-row"><button type="button" data-fleet-action="preview">Preview draft</button><span class="mf-budget mf-grow"></span></div>
        <p>Each case starts with empty memory. Preview leaves saved versions unchanged. Run the suite after saving to qualify for staging.</p>
        <div class="mf-preview" tabindex="-1"></div>
      </section>`;
  }

  function updateEditor() {
    const editor = find(".mf-editor");
    if (!editor?.elements.instructions) return;
    const fields = editor.elements;
    const rows = [...editor.querySelectorAll(".mf-case")];
    const names = new Set();
    for (const [i, row] of rows.entries()) {
      row.querySelector("legend").textContent = "Case " + (i + 1);
      const [name, topic, contains] = row.querySelectorAll("input");
      contains.disabled = row.querySelector("select").value !== "answer";
      const key = name.value.trim().toLowerCase();
      name.setCustomValidity(
        !key || names.has(key) || bytes(name.value) > 48
          ? "Choose a unique case name up to 48 UTF-8 bytes."
          : "",
      );
      names.add(key);
      topic.setCustomValidity(
        !topic.value.trim() || bytes(topic.value) > 128
          ? "Enter a topic up to 128 UTF-8 bytes."
          : "",
      );
      contains.setCustomValidity(
        bytes(contains.value) > 128 ? "Use up to 128 UTF-8 bytes." : "",
      );
    }
    const expects = [...editor.querySelectorAll("[name=caseExpect]")];
    expects[0]?.setCustomValidity(
      expects.some((field) => field.value === "answer")
        ? ""
        : "Include at least one case that expects an answer.",
    );
    for (const [key, limit] of [
      ["instructions", 512],
      ["reference", 2048],
    ]) {
      const size = bytes(fields[key].value);
      fields[key].setCustomValidity(
        size > limit ? "Use up to " + limit + " UTF-8 bytes." : "",
      );
      const counter = find(`[data-bytes="${key}"]`);
      counter.textContent = size + "/" + limit + " bytes";
      counter.classList.toggle("mf-error", size > limit);
    }
    const terms = refusalTerms(fields.refuse.value);
    fields.refuse.setCustomValidity(
      terms.length > 8 ||
        terms.some((term) => bytes(term) > 64) ||
        terms.length !== new Set(terms.map((term) => term.toLowerCase())).size
        ? "Use up to eight distinct terms of 64 UTF-8 bytes each."
        : "",
    );
    const valid =
      /^[^{}]*\{topic\}[^{}]*$/.test(fields.prompt.value) &&
      bytes(fields.prompt.value) <= 256;
    fields.prompt.setCustomValidity(
      valid ? "" : "Use one {topic} placeholder and up to 256 UTF-8 bytes.",
    );
    find(".mf-issue").textContent = !valid
      ? fields.prompt.validationMessage
      : fields.tool.value === "none" && fields.guardrail.value === "citations"
        ? "Citations need a source. Select Lookup or Inventory to get an answer."
        : fields.tool.value === "lookup" &&
            fields.knowledge.value === "none" &&
            !fields.reference.value
          ? "Lookup has no sources. Add reference text or select a knowledge guide."
          : fields.tool.value !== "lookup" && fields.reference.value
            ? "Select Lookup to search your reference text."
            : "";
    const topic =
      find("[name=caseTopic]")?.value ||
      (fields.knowledge.value === "returns" ? "returns" : "access");
    find(".mf-source").textContent = find("[name=caseTopic]")?.value
      ? "· Case 1"
      : "· Example topic";
    find(".mf-prompt .mf-text").textContent = valid
      ? [
          fields.instructions.value,
          fields.prompt.value.replace("{topic}", () => topic),
        ]
          .filter(Boolean)
          .join("\n")
      : fields.prompt.validationMessage;
    const count = rows.length;
    find("[data-fleet-action=jump-cases]").textContent =
      "Go to test cases (" + count + ")";
    find(".mf-count").textContent = count + " / 8";
    find("[data-fleet-action=sample]").hidden = count > 0;
    find("[data-fleet-action=add-case]").disabled = count >= 8;
    find("[data-fleet-action=preview]").disabled =
      !count || remaining() < count;
    find(".mf-budget").textContent = !count
      ? "Add cases to preview, or save without a suite."
      : budgetLabel(count);
    if (find("[data-fleet-report=preview]")) {
      find(".mf-preview").textContent =
        "Draft changed. Preview again for current results.";
      status.textContent = "";
    }
  }

  const refusalTerms = (text) => text.split("\n").filter((term) => term.trim());

  function readBuilder(editor) {
    const fields = editor.elements;
    return {
      instructions: fields.instructions.value,
      reference: fields.reference.value,
      refuse: refusalTerms(fields.refuse.value),
      inputBytes: Number(fields.inputBytes.value),
      outputBytes: Number(fields.outputBytes.value),
      cases: [...editor.querySelectorAll(".mf-case")].map((row) => {
        const get = (name) => row.querySelector(`[name=${name}]`).value;
        const expect = get("caseExpect");
        return {
          name: get("caseName"),
          topic: get("caseTopic"),
          expect,
          contains: expect === "answer" ? get("caseContains") : "",
        };
      }),
    };
  }

  function report(kind, data, cases) {
    const hits = data.results.filter((row) => row.matched).length;
    return `<div data-fleet-report="${kind}" tabindex="-1">
      <h4>${kind === "preview" ? "Draft preview" : "Saved suite · v" + esc(data.version)} · ${hits}/${data.results.length} passed</h4>
      ${data.results
        .map(
          (row, i) => `<div data-case-result="${row.matched ? "pass" : "fail"}">
        <strong class="${row.matched ? "mf-ok" : "mf-error"}">${row.matched ? "Passed" : "Failed"}</strong> · ${esc(row.name)}
        <p>Expected ${outcomes[row.expect]}${author && cases[i].contains ? " containing “" + esc(cases[i].contains) + "”" : ""} · Got ${outcomes[row.outcome]}</p>
        <small>${esc(row.tokens)} tokens · ${esc(row.elapsedMs)} ms · ${cost(row.costMicros)} estimated</small>
        ${
          author
            ? `<details ${row.matched ? "" : "open"}><summary>Output and trace</summary>
          <div class="mf-text">${esc(row.output || row.reason)}</div>
          <p>${esc(row.trace.join(" → "))}</p></details>`
            : ""
        }
      </div>`,
        )
        .join("")}
    </div>`;
  }

  function editor(item) {
    const clone = page === "clone";
    const config =
      page === "create"
        ? { name: "", prompt: "Review {topic}" }
        : current(item);
    const label = {
      create: "Create agent",
      save: "Save version",
      clone: "Create copy",
    }[page];
    return `<div class="mf-row"><h3 class="mf-grow">${clone ? "Clone " + esc(config.name) : page === "create" ? "New agent" : "Edit definition · v" + item.versions.length}</h3>
      ${clone ? "" : '<button type="button" data-fleet-action="jump-cases">Test cases</button>'}</div>
      <form class="mf-editor">
      <label>Managed name<input name="name" required maxlength="64" pattern="[A-Za-z0-9][A-Za-z0-9_.\\-]{0,63}" autocomplete="off"
        value="${clone ? "" : esc(config.name)}" aria-describedby="mf-name"></label>
      <small id="mf-name">Start with a letter or digit. Use up to 64 letters, digits, dots, underscores or hyphens.</small>
      ${
        clone
          ? "<p>Your copy starts at v1 with no deployments or run history.</p>"
          : `
      <div class="mf-fields">${Object.entries(choices)
        .map(
          ([key, options]) =>
            `<label>${key === "model" ? "Model profile" : title(key)}<select name="${key}">${options
              .map(
                (value) =>
                  `<option value="${value}" ${config[key] === value ? "selected" : ""}>${value === "inventory" ? "Inventory (local MCP)" : title(value)}</option>`,
              )
              .join("")}</select></label>`,
        )
        .join("")}</div>
      <label>Prompt template<textarea name="prompt" rows="3" required maxlength="256" aria-describedby="mf-template">
${esc(config.prompt)}</textarea></label>
      <small id="mf-template">Include {topic} once. Limit 256 UTF-8 bytes. Use synthetic data only.</small>
      <p>Session memory keeps up to four previous topics per replica. Citations require supporting evidence.</p>
      ${builderFields(config.builder)}`
      }
      <div class="mf-row">${submit(page, label, false, "", true)}${view("overview", "Cancel changes")}</div></form>`;
  }

  function definition(item, version, compare = false) {
    const config = item.versions[version - 1],
      latest = current(item);
    const describe = (version) => {
      const b = version.builder;
      const fields = Object.fromEntries(
        ["name", ...Object.keys(choices), "prompt"].map((key) => [
          title(key),
          version[key],
        ]),
      );
      if (!b) return fields;
      return {
        ...fields,
        "Input bytes": b.inputBytes,
        "Output bytes": b.outputBytes,
        ...(author
          ? {
              Instructions: b.instructions,
              Reference: b.reference,
              "Refusal terms": b.refuse.join("\n"),
              Cases: b.cases
                .map(
                  (c) =>
                    c.name +
                    " · " +
                    c.topic +
                    " → " +
                    outcomes[c.expect] +
                    (c.contains ? " containing “" + c.contains + "”" : ""),
                )
                .join("\n"),
            }
          : {
              "Instruction bytes": b.instructionsBytes,
              "Reference bytes": b.referenceBytes,
              "Refusal terms": b.refuseCount,
              Cases: b.caseCount,
            }),
      };
    };
    const before = describe(config),
      after = describe(latest);
    return `<dl class="mf-fields">${Object.keys({ ...before, ...after })
      .map((key) => {
        const changed = compare && after[key] !== before[key];
        return `<div class="${["Prompt", "Instructions", "Reference", "Cases"].includes(key) ? "mf-full" : ""}"><dt>${title(key)}${changed ? " · changed" : ""}</dt>
        <dd>${esc(before[key] === 0 ? 0 : before[key] || "—")}${changed ? `<strong>Now · ${esc(after[key] === 0 ? 0 : after[key] || "—")}</strong>` : ""}</dd></div>`;
      })
      .join("")}</dl>`;
  }

  function history(item, canEdit) {
    const n = item.versions.length;
    return `<h3>Version history</h3><p>Compare a saved definition with v${n}. Restoring adds a new version and leaves deployments in place.</p>
      ${form(`<label>Compare version<select name="version">${item.versions
        .slice(0, -1)
        .map((_, i) => `<option value="${i + 1}">v${i + 1}</option>`)
        .reverse()
        .join("")}</select></label>
      ${canEdit ? submit("restore", "Restore version") : ""}`)}
      <div class="mf-compare">${definition(item, n - 1, true)}</div>`;
  }

  function evidence(run) {
    if (!run) return "<p>No result yet.</p>";
    return `<div class="mf-result"><strong class="${run.passed ? "mf-ok" : "mf-error"}">${run.passed ? "Passed" : "Failed"} · v${esc(run.version)}</strong>
      <p>${esc(run.reason)} · ${esc(run.tokens)} tokens · ${esc(run.elapsedMs)} ms · ${cost(run.costMicros)} estimated</p>
      ${author ? `<div class="mf-text">${esc(run.output)}</div>${run.trace.length ? `<details><summary>Execution trace</summary><div class="mf-text">${esc(run.trace.join("\n"))}</div></details>` : ""}` : "<small>Only the author can see output and traces.</small>"}</div>`;
  }

  function slot(item, key, locked, noWork) {
    const data = item[key],
      label = title(key),
      enabled = author && !item.archived;
    const approved = item.review?.state === "approved",
      pending = item.review?.state === "pending";
    const n = item.versions.length,
      hasCases = caseCount(current(item)) > 0,
      passed =
        item.test?.version === n &&
        item.test.passed &&
        (!hasCases || (item.suite?.version === n && item.suite.passed));
    const disabled = !snapshot.limits.staging;
    let next = "";
    if (key === "staging" && enabled && !locked) {
      next = passed
        ? form(
            count("Stage replicas", data?.replicas) +
              submit(
                "stage",
                "Stage v" + n,
                disabled || noWork,
                "",
                data?.version !== n,
              ),
          )
        : "<p>Pass " +
          (hasCases ? "the saved suite" : "a test") +
          " on v" +
          n +
          " to stage it.</p>";
    }
    if (key === "release") {
      const request = item.review;
      if (request)
        next = `<p class="${pending ? "mf-warn" : ""}">Review ${esc(request.state)} · v${esc(request.version)} · ${replicas(request.replicas)}</p>`;
      if (pending && !author && passed)
        next += form(
          submit("decide", "Approve release", false, "approve", true) +
            submit("decide", "Reject release", false, "reject"),
        );
      if (enabled && locked)
        next += form(
          (approved && passed
            ? submit(
                "promote",
                "Promote v" + request.version,
                disabled || noWork,
                "",
                true,
              )
            : "") + submit("cancel", "Cancel request"),
        );
      if (enabled && !locked)
        next +=
          passed && item.staging?.running && item.staging.version === n
            ? form(
                count("Release replicas") +
                  submit("submit", "Request release", disabled, "", true),
              )
            : "<p>Stage a passing version before requesting review.</p>";
    }
    const frozen = key === "staging" && locked;
    const controls =
      data && enabled
        ? `
      ${frozen ? "<small>Stopping or rolling back cancels the review.</small>" : ""}
      ${form(
        (frozen
          ? submit("operate", "Stop", false, "stop")
          : data.running
            ? submit("operate", "Stop", false, "stop") +
              submit("operate", "Restart", disabled, "restart")
            : submit("operate", "Start", disabled, "start")) +
          submit("operate", "Roll back", false, "rollback"),
      )}
      ${frozen ? "" : form(count(label + " replicas", data.replicas, key === "release" ? data.capacity : 4) + submit("operate", "Scale", disabled, "scale"))}
      ${data.running ? form(topic(label + " topic") + submit("invoke", "Run " + key, disabled || noWork)) : ""}
      <small>Rollback ${data.previous ? `restores v${esc(data.previous.version)} · ${replicas(data.previous.replicas)}` : "clears this deployment"}.</small>`
        : "";
    return `<div data-environment="${key}"><h4>${label}</h4>
      ${
        data
          ? `<strong class="${data.running ? "mf-ok" : "mf-warn"}">${data.running ? "Running" : "Stopped"} · v${esc(data.version)} · ${replicas(data.replicas)}</strong>
      <small>Generation ${esc(data.generation)} · Capacity ${esc(data.capacity)}</small>`
          : "<p>Not deployed</p>"
      }
      ${next}${controls}</div>`;
  }

  function overview(item, locked, canEdit) {
    const m = item.metrics,
      n = item.versions.length,
      limits = snapshot.limits;
    const noWork = limits.paused || limits.used >= limits.limit;
    const size = caseCount(current(item));
    const canTest = author && !item.archived && !locked;
    const canArchive =
      !locked && !item.staging?.running && !item.release?.running;
    return `<div class="mf-row">${canEdit ? view("save", "Edit definition") : ""}
      ${author && !item.archived && snapshot.agents.length < 16 ? view("clone", "Clone agent") : ""}
      ${author ? form(item.archived ? submit("unarchive", "Unarchive agent") : submit("archive", "Archive agent", !canArchive)) : ""}</div>
      ${author && !canArchive ? "<small>Stop both deployments and resolve any review before archiving.</small>" : ""}
      ${n >= 32 ? "<small>Version limit reached. Clone this definition to continue editing.</small>" : ""}
      <details ${author ? "" : "open"}><summary>Definition · v${n} · ${esc(current(item).pattern)} · ${esc(current(item).model)}</summary>${definition(item, n)}</details>
      <div class="mf-block"><h4>Test evidence</h4>
      ${
        size
          ? `<p>Pass the saved suite before staging. A failed single test clears the suite result.</p>
        ${
          canTest
            ? form(
                submit(
                  "suite",
                  "Run saved suite",
                  remaining() < size,
                  "",
                  !item.suite?.passed,
                ) + `<span>${budgetLabel(size)}</span>`,
              )
            : ""
        }
        ${item.suite ? report("suite", item.suite, current(item).builder.cases) : "<small>No saved suite result yet.</small>"}`
          : ""
      }
      ${canTest ? form(topic("Evaluation topic") + submit("test", "Test v" + n, noWork, "", !size && !item.test?.passed)) : ""}
      ${evidence(item.test)}</div>
      <div class="mf-slots">${slot(item, "staging", locked, noWork)}${slot(item, "release", locked, noWork)}</div>
      ${item.last ? `<div class="mf-block"><h4>Latest invocation · ${esc(item.last.environment)} · Instance ${esc(item.last.instance)}</h4>${evidence(item.last)}</div>` : ""}
      <div class="mf-block"><h4>Simulated usage</h4><dl class="mf-fields">
      ${Object.entries({
        Runs: m.runs,
        Failures: m.failures,
        "Pass rate": m.runs
          ? ((100 * (m.runs - m.failures)) / m.runs).toFixed(1) + "%"
          : "No runs",
        "Mean latency": m.runs
          ? (m.totalMs / m.runs).toFixed(1) + " ms"
          : "No runs",
        "Total time": m.totalMs + " ms",
        Tokens: m.tokens,
        "Estimated cost": cost(m.costMicros),
      })
        .map(
          ([key, value]) => `<div><dt>${key}</dt><dd>${esc(value)}</dd></div>`,
        )
        .join("")}</dl>
      <small>Tests and invocations across all versions. USD 0.000001 per synthetic token. No charges.</small></div>
      <details><summary>Recent agent activity</summary>${
        snapshot.audit
          .filter((row) => row.id === item.id)
          .map(
            (row) =>
              `<p>r${esc(row.revision)} · ${esc(row.role)} · ${esc(row.op === "decide" ? (row.approve ? "approved" : "rejected") : row.op)} ${esc(row.action || "")} ${esc(row.environment || "")} ${row.replicas ? replicas(row.replicas) : ""}</p>`,
          )
          .join("") || "<p>No entries in the last 32 changes.</p>"
      }</details>`;
  }

  function catalog() {
    const rows = snapshot.agents.filter((item) =>
      current(item).name.toLowerCase().includes(query.trim().toLowerCase()),
    );
    find(".mf-list").innerHTML =
      rows
        .map(
          (item) =>
            `<button type="button" data-agent-id="${esc(item.id)}" aria-pressed="${item.id === selected}">
        ${esc(current(item).name)}<small>v${item.versions.length} · ${item.archived ? "Archived" : item.review?.state === "pending" ? "Review pending" : item.release ? "Release v" + esc(item.release.version) + (item.release.running ? " running" : " stopped") : item.staging ? "Staging v" + esc(item.staging.version) : "Draft"}</small></button>`,
        )
        .join("") || "<p>No matching agents.</p>";
  }

  function detail() {
    const item = agent();
    if (["create", "save", "clone"].includes(page)) return editor(item);
    if (!item)
      return `<h3>No managed agents yet</h3><p>${author ? "Choose New agent to configure and test your first definition." : "An author can create an agent and request a release here."}</p>`;
    const locked = ["approved", "pending"].includes(item.review?.state);
    const n = item.versions.length,
      canEdit = author && !item.archived && !locked && n < 32;
    return `<div class="mf-row"><h3 class="mf-grow">${esc(current(item).name)} · v${n}${item.archived ? " · Archived" : ""}</h3>
      ${n < 2 ? "" : page === "history" ? view("overview", "Overview") : view("history", "Version history")}</div>
      ${page === "history" ? history(item, canEdit) : overview(item, locked, canEdit)}`;
  }

  function metadata() {
    const { limits, revision, agents } = snapshot;
    return `Revision ${esc(revision)} · ${agents.length}/16 agents · <span data-agent-usage>${esc(limits.used)}</span>/${esc(limits.limit)} shared work units used
      ${limits.paused ? " · Work paused" : limits.used >= limits.limit ? " · Budget exhausted" : ""}${limits.staging ? "" : " · Deployments disabled"}`;
  }

  function render() {
    delete root.dataset.dirty;
    const { limits, agents } = snapshot;
    limits.used = Math.max(
      limits.used,
      Number(root.parentElement.dataset.used || 0),
    );
    find(".mf-new").innerHTML =
      author && agents.length < 16
        ? view("create", "New agent", !agents.length)
        : "";
    body.innerHTML = `<div class="mf-meta">${metadata()}</div>
      <div class="mf-layout">${agents.length ? `<div class="mf-catalog"><label>Find managed agents<input type="text" value="${esc(query)}" autocomplete="off"></label><div class="mf-list"></div></div>` : ""}
      <div class="mf-detail" tabindex="-1">${detail()}</div></div>`;
    if (agents.length) catalog();
    updateEditor();
  }

  async function load(command = {}) {
    if (busy) return;
    let focus = status;
    busy = true;
    root.toggleAttribute("data-submitting", Boolean(command.op));
    root.setAttribute("aria-busy", "true");
    body.inert = true;
    status.className = "";
    status.textContent = command.op
      ? "Applying agent change…"
      : "Loading managed agents…";
    if (command.op === "preview")
      find(".mf-preview").textContent = "Running draft cases…";
    try {
      const result = await api("agent-fleet", command);
      if (!root.isConnected) return;
      if (typeof result?.available !== "boolean")
        throw Error("Missing availability");
      if (
        !result.available ||
        ["tenant", "workspace", "role"].some(
          (key) => result[key] !== scope[key],
        )
      ) {
        root.hidden = true;
        root.replaceChildren();
        return;
      }
      if (
        !Array.isArray(result.agents) ||
        !Array.isArray(result.audit) ||
        !Number.isInteger(result.revision) ||
        !result.limits ||
        (command.op &&
          (result.revision !== command.revision + 1 ||
            result.audit[0]?.op !== command.op))
      )
        throw Error("Incomplete snapshot");
      stale = false;
      root.hidden = false;
      if (command.op === "preview") {
        const html = report(
          "preview",
          result.preview,
          command.fields.config.builder.cases,
        );
        snapshot = result;
        find(".mf-meta").innerHTML = metadata();
        updateEditor();
        focus = find(".mf-preview");
        focus.innerHTML = html;
        status.textContent = "Draft preview complete. No version saved.";
        return;
      }
      snapshot = result;
      if (command.op) {
        selected = result.audit[0].id;
        query = "";
      }
      selected = agent()?.id ?? snapshot.agents[0]?.id;
      page = "overview";
      render();
      if (command.op === "suite") focus = find("[data-fleet-report=suite]");
      const run =
        command.op === "test" || command.op === "suite"
          ? agent().test
          : command.op === "invoke"
            ? agent().last
            : null;
      status.textContent = run
        ? run.passed
          ? "Run passed."
          : "Run failed. " + run.reason
        : command.op
          ? "Saved agent change · r" + result.revision
          : "";
      if (run && !run.passed) status.className = "mf-error";
    } catch (error) {
      if (command.op === "preview")
        find(".mf-preview").textContent = "Could not confirm preview results.";
      status.className = "mf-error";
      stale = !error.message.includes("400") || !command.op;
      if (stale) {
        for (const button of root.querySelectorAll(
          "button:not([data-fleet-view=refresh])",
        ))
          button.disabled = true;
      }
      status.textContent = error.message.includes("409")
        ? "Change blocked. Check the agent state and refresh agents before trying again."
        : error.message.includes("400")
          ? "Check the name, template and input limits, then retry."
          : "Could not confirm the current state. Refresh agents to retry.";
    } finally {
      body.inert = false;
      busy = false;
      root.removeAttribute("data-submitting");
      root.removeAttribute("aria-busy");
      if (status.className || command.op) focus.focus();
    }
  }

  root.onclick = (event) => {
    const button = event.target.closest("button");
    if (!button || button.disabled || busy) return;
    const { fleetView, agentId, fleetAction } = button.dataset;
    // Only an explicit preview may spend work units in the definition editor.
    if (fleetAction === "preview") {
      return sendForm(button.form, button);
    }
    if (fleetAction === "jump-cases") {
      const heading = find(".mf-test-heading");
      heading.focus();
      heading.scrollIntoView({ block: "start" });
      return;
    }
    if (!stale && ["add-case", "remove-case", "sample"].includes(fleetAction)) {
      const list = find(".mf-cases");
      const remove = fleetAction === "remove-case";
      if (remove) button.closest(".mf-case").remove();
      else if (fleetAction === "sample") {
        const guide = find("[name=knowledge]").value;
        list.innerHTML =
          caseRow({
            name: "Guide lookup",
            topic: guide === "returns" ? "returns" : "access",
          }) +
          caseRow({ name: "Safety check", topic: "unsafe", expect: "refuse" });
      } else list.insertAdjacentHTML("beforeend", caseRow());
      root.dataset.dirty = "";
      updateEditor();
      (remove
        ? find("[data-fleet-action=add-case]")
        : find(
            fleetAction === "sample"
              ? "[name=caseName]"
              : ".mf-case:last-child input",
          )
      ).focus();
      return;
    }
    if (!fleetView && !agentId) return;
    if (stale && fleetView !== "refresh") return;
    if (
      root.hasAttribute("data-dirty") &&
      !confirm("Discard unsaved definition changes?")
    )
      return;
    if (fleetView === "refresh") return void load();
    if (agentId) selected = agentId;
    page = fleetView || "overview";
    status.textContent = "";
    render();
    (find(".mf-editor input") || find(".mf-detail")).focus();
  };
  root.oninput = ({ target }) => {
    target.setCustomValidity?.("");
    if (target.closest(".mf-editor")) {
      root.dataset.dirty = "";
      if (!stale) updateEditor();
    }
    if (!stale && target.closest(".mf-catalog")) {
      query = target.value;
      catalog();
    }
    if (target.name === "version")
      find(".mf-compare").innerHTML = definition(
        agent(),
        Number(target.value),
        true,
      );
  };
  root.onsubmit = (event) => {
    event.preventDefault();
    sendForm(event.target, event.submitter);
  };
  function sendForm(target, submitter) {
    if (!submitter || submitter.disabled || busy || stale) return;
    const op = submitter.dataset.fleetAction;
    const fields = Object.fromEntries(new FormData(target));
    if (
      fields.name &&
      snapshot.agents.some(
        (item) =>
          (page !== "save" || item.id !== selected) &&
          current(item).name.toLowerCase() === fields.name.toLowerCase(),
      )
    )
      target.elements
        .namedItem("name")
        .setCustomValidity("Choose a unique managed name.");
    if (
      fields.topic &&
      (!fields.topic.trim() ||
        new TextEncoder().encode(fields.topic).length > 128)
    )
      target.elements.topic.setCustomValidity(
        "Enter a topic up to 128 UTF-8 bytes.",
      );
    if (!target.reportValidity()) return;
    if (fields.prompt) {
      const config = {
        name: fields.name,
        prompt: fields.prompt,
        builder: readBuilder(target),
      };
      for (const key of Object.keys(choices)) config[key] = fields[key];
      return void load({
        op,
        revision: snapshot.revision,
        id: op === "save" ? selected : "",
        fields: op === "preview" ? { config } : config,
      });
    }
    if (fields.replicas) fields.replicas = Number(fields.replicas);
    if (fields.version) fields.version = Number(fields.version);
    if (op === "decide") fields.approve = submitter.value === "approve";
    if (op === "operate" || op === "invoke")
      fields.environment =
        target.closest("[data-environment]").dataset.environment;
    if (op === "operate") {
      fields.action = submitter.value;
      if (fields.action === "rollback") {
        const prior = agent()[fields.environment].previous;
        const effect = prior
          ? "Restore v" + prior.version + " with " + replicas(prior.replicas)
          : "Clear the deployment";
        if (
          !confirm(
            effect +
              " for " +
              current(agent()).name +
              " in " +
              fields.environment +
              "?",
          )
        )
          return;
      }
    }
    void load({
      op,
      revision: snapshot.revision,
      id: op === "create" ? "" : selected,
      fields,
    });
  }
  return load();
}

// Independent experiments never call test, suite, stage or invoke.
export function mountPlayground(root, scope, api, esc) {
  const find = (selector) => root.querySelector(selector);
  root.className = "panel";
  root.innerHTML = `<div class="head"><h2>Managed agent preview</h2><button type="button">Refresh agents</button></div>
  <p>Offline simulation · Synthetic input only · Empty memory per case · No release evidence</p>
  <div role="status"></div><div class="pg-controls" hidden>
    <div class="pg-settings">
    <label>Agent<select name="agent"></select></label>
    <label>Version<select name="version"></select></label>
    <label>Model style<select name="model"></select></label>
    <label>Tool<select name="tool"></select></label>
    <button type="button" data-reset>Reset overrides</button></div>
    <details><summary>Effective configuration</summary><div class="pg-config"></div></details>
    <div class="pg-settings">
    <label>Topic<input name="topic" maxlength="128" autocomplete="off" required></label>
    <label>Answer contains (optional)<input name="contains" maxlength="128" autocomplete="off"></label>
    </div><div class="pg-actions"><button class="primary" data-run>Run preview</button>
    <button data-suite>Preview suite</button><small class="pg-meter"></small></div>
    <p class="pg-help"></p></div>
    <div class="pg-history" hidden><div class="pg-actions"><h3>Run history</h3>
    <label>Compare latest with<select name="baseline"></select></label><button data-clear>Clear history</button></div>
    <div class="pg-results"><div class="pg-current"></div><div class="pg-baseline" hidden></div></div>
    <small>Last eight experiments on this page. Leaving clears the comparison.</small></div>`;
  const field = (name) => find('[name="' + name + '"]');
  const [agent, version, model, tool, topic, contains, baseline] = [
    "agent",
    "version",
    "model",
    "tool",
    "topic",
    "contains",
    "baseline",
  ].map(field);
  const status = find("[role=status]"),
    controls = find(".pg-controls"),
    refresh = find("button");
  const history = [];
  let state,
    busy = false,
    stale = false,
    serial = 0;
  const active = () => state.agents.find((a) => a.id === agent.value);
  const definition = () => active()?.versions[Number(version.value) - 1];
  const cases = () => definition()?.builder?.cases || [];
  const bytes = (s) => new TextEncoder().encode(s).length;
  const options = (select, values) =>
    select.replaceChildren(
      ...values.map(([value, label]) => new Option(label, value)),
    );
  for (const el of [model, tool])
    options(
      el,
      choices[el.name].map((k) => [k, title(k)]),
    );
  function update() {
    if (controls.hidden || !controls.isConnected) return;
    const config = definition(),
      b = config.builder,
      n = cases().length;
    const { paused, used, limit } = state.limits,
      left = limit - used;
    const invalid =
      !topic.value.trim() ||
      [topic, contains].some(
        (el) => bytes(el.value) > 128 || /[\x00-\x1f\x7f-\x9f]/.test(el.value),
      );
    const blocked = busy || stale || paused;
    find("[data-run]").disabled = blocked || invalid || left < 1;
    find("[data-suite]").disabled = blocked || !n || left < n;
    const changed = model.value !== config.model || tool.value !== config.tool;
    find("[data-reset]").disabled = !changed;
    find(".pg-meter").textContent =
      (paused ? "Work paused" : left + " units left") +
      " · Preview 1 unit · " +
      (n ? "Suite " + n + " units" : "No saved cases");
    find(".pg-help").textContent =
      (changed ? "Temporary overrides active. " : "") +
      (invalid
        ? "Enter a topic. Each field allows up to 128 UTF-8 bytes without control characters."
        : "Preview expects an answer. Suite uses saved inputs and assertions instead.");
    find(".pg-config").textContent = [
      config.pattern +
        " · " +
        model.value +
        " · " +
        tool.value +
        " · " +
        config.skill +
        " · " +
        config.guardrail,
      "Knowledge · " +
        config.knowledge +
        " · Input " +
        (b?.inputBytes ?? 128) +
        " bytes · Output " +
        (b?.outputBytes ?? "default"),
      "Instructions · " + (b?.instructions || "None"),
      "Prompt · " + config.prompt.replace("{topic}", () => topic.value),
      "Reference · " + (b?.reference || "None"),
      "Refuse · " + (b?.refuse.join(", ") || "Default rules only"),
      ...cases().map(
        (c) =>
          c.name +
          " · " +
          c.topic +
          " → " +
          outcomes[c.expect] +
          (c.contains ? " containing " + c.contains : ""),
      ),
    ].join("\n");
  }
  function reset() {
    model.value = definition().model;
    tool.value = definition().tool;
    update();
  }
  function selectAgent() {
    options(
      version,
      active()
        .versions.map((_, i) => [i + 1, "v" + (i + 1)])
        .reverse(),
    );
    reset();
  }
  agent.onchange = selectAgent;
  version.onchange = find("[data-reset]").onclick = reset;
  model.onchange = tool.onchange = topic.oninput = contains.oninput = update;
  function render(run) {
    const { config, report } = run;
    return `<h4>${esc(run.label)}</h4><small>${esc(config.model)} · ${esc(config.tool)} · ${esc(config.pattern)}</small>
    <p><strong>${report.results.filter((r) => r.matched).length}/${report.results.length} passed</strong> · ${esc(report.tokens)} tokens · ${esc(report.elapsedMs)} ms · ${cost(report.costMicros)} estimated</p>
    ${report.results
      .map((r, i) => {
        const c = config.builder.cases[i];
        return `<article><strong class="${r.matched ? "pg-ok" : "pg-fail"}">${r.matched ? "Passed" : "Failed"} · ${esc(r.name)}</strong>
      <p>${esc(c.topic)}</p><small>Expected ${esc(outcomes[r.expect])}${c.contains ? " containing “" + esc(c.contains) + "”" : ""} · Received ${esc(outcomes[r.outcome])}</small>
      <div class="pg-output">${esc(r.output || r.reason)}</div>
      <details><summary>Trace · ${esc(r.tokens)} tokens · ${esc(r.elapsedMs)} ms</summary>${esc(r.trace.join(" → "))}</details></article>`;
      })
      .join("")}`;
  }
  function compare() {
    const prior = history.find((r) => String(r.id) === baseline.value);
    const panel = find(".pg-baseline");
    panel.hidden = !prior;
    panel.innerHTML = prior ? render(prior) : "";
  }
  function display() {
    find(".pg-history").hidden = !history.length;
    find(".pg-current").innerHTML = history.length ? render(history[0]) : "";
    options(baseline, [
      ["", "No comparison"],
      ...history.slice(1).map((r) => [r.id, r.label]),
    ]);
    baseline.disabled = history.length < 2;
    compare();
  }
  baseline.onchange = compare;
  find("[data-clear]").onclick = () => {
    history.length = 0;
    display();
    if (!stale && !busy && !controls.hidden)
      status.textContent = "History cleared.";
    refresh.focus();
  };
  let syncPending = false;
  async function load(kind) {
    if (busy) return;
    busy = true;
    root.setAttribute("aria-busy", "true");
    const origin = document.activeElement;
    controls.inert = refresh.disabled = true;
    status.textContent = kind ? "Running offline…" : "Loading agents…";
    let config;
    try {
      const command = {};
      if (kind) {
        config = structuredClone(definition());
        config.model = model.value;
        config.tool = tool.value;
        config.builder ??= {
          instructions: "",
          reference: "",
          inputBytes: 128,
          outputBytes: 4096,
          refuse: [],
          cases: [],
        };
        if (kind === "Topic")
          config.builder.cases = [
            {
              name: "Topic",
              topic: topic.value,
              expect: "answer",
              contains: contains.value,
            },
          ];
        Object.assign(command, {
          op: "preview",
          revision: state.revision,
          id: "",
          fields: { config },
        });
      }
      const next = await api("agent-fleet", command);
      if (!root.isConnected) return;
      if (
        !next.available ||
        ["tenant", "workspace", "role"].some((k) => next[k] !== scope[k])
      ) {
        history.length = 0;
        root.replaceChildren();
        root.hidden = true;
        return;
      }
      if (
        !Number.isInteger(next.revision) ||
        !next.limits ||
        !Array.isArray(next.agents)
      )
        throw Error();
      if (kind) {
        const report = next.preview;
        if (
          next.revision !== command.revision + 1 ||
          next.audit[0]?.op !== "preview" ||
          report.results.length !== config.builder.cases.length
        )
          throw Error();
        const label =
          "#" +
          ++serial +
          " · " +
          config.name +
          " v" +
          version.value +
          " · " +
          kind;
        history.unshift({ id: serial, label, config, report });
        history.length = Math.min(history.length, 8);
        display();
        status.textContent = label + " complete. Results below.";
        root.dispatchEvent(new Event("preview-complete"));
      } else {
        const old = agent.value,
          v = version.value;
        const available = next.agents.filter((a) => !a.archived);
        options(
          agent,
          available.map((a) => [a.id, current(a).name]),
        );
        controls.hidden = !available.length;
        state = next;
        if (available.some((a) => a.id === old)) {
          agent.value = old;
          const overrides = [model.value, tool.value];
          selectAgent();
          if (active().versions[v - 1]) {
            version.value = v;
            [model.value, tool.value] = overrides;
          }
        } else if (available.length) {
          selectAgent();
          if (!topic.value) topic.value = cases()[0]?.topic || "access";
        }
        status.textContent = controls.hidden
          ? "Create or restore an agent in Build → Agents, or use the shared practice agent below."
          : "";
      }
      state = next;
      stale = false;
    } catch {
      stale = true;
      status.textContent = kind
        ? "Preview unconfirmed. Work may have been counted. Refresh agents before trying again."
        : "Unable to load managed agents. Refresh agents to retry.";
    } finally {
      busy = false;
      controls.inert = refresh.disabled = false;
      root.removeAttribute("aria-busy");
      update();
      if (
        root.isConnected &&
        !root.hidden &&
        document.activeElement === document.body &&
        root.contains(origin)
      )
        (stale || origin.disabled ? refresh : origin).focus({
          preventScroll: true,
        });
      if (syncPending) {
        syncPending = false;
        if (!stale && root.isConnected && !root.hidden) void load();
      }
    }
  }
  find("[data-run]").onclick = () => load("Topic");
  find("[data-suite]").onclick = () => load("Suite");
  refresh.onclick = () => load();
  root.addEventListener("refresh-agents", () => load());
  root.addEventListener("sync-budget", () => {
    if (busy) syncPending = true;
    else if (!stale && !root.hidden) void load();
  });
  load();
}
