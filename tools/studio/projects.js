// Each open dialog starts from an authenticated read. Inspecting a selection
// never changes the active Studio document or its request scope.
const escape = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const title = (name) => name.charAt(0).toUpperCase() + name.slice(1);
const nameInput =
  'required minlength="1" maxlength="40" pattern="[A-Za-z][A-Za-z0-9_\\-]{0,39}" title="Start with a letter. Use letters, digits, underscores or hyphens." autocomplete="off"';
const option = (value, label, selected) =>
  `<option value="${escape(value)}" ${selected === value ? "selected" : ""}>${escape(label)}</option>`;
const section = (id, label, html) =>
  `<details name="project-tools"><summary id="project-${id}">${label}</summary><div class="pr-body">${html}</div></details>`;

function scopes(projects) {
  return projects.flatMap((project) =>
    Object.entries(project.environments).map(([name, env]) => ({
      ...env,
      project,
      name,
      label: project.name + " / " + title(name),
    })),
  );
}

function templateTools(env, all, author) {
  const peers = all.filter(
    ({ project }) =>
      project.org === env.project.org && project.id !== env.project.id,
  );
  const items = env.resources.map(
    ({ name, text, source, targets = [] }, index) => {
      const label = peers.find((item) => item.id === source)?.label;
      const local = !source && author;
      const candidates = peers.filter(
        (item) => !item.project.archived && !targets.includes(item.id),
      );
      return `<article>
      <h4>${escape(name)}</h4>
      <small>${source ? "Shared from " + escape(label || "another project") : "Local template"}</small>
      <p class="pr-text">${escape(text)}</p>
      ${
        local
          ? targets
              .map(
                (id) => `<div class="pr-row">
        <span>${escape(peers.find((item) => item.id === id)?.label || "Shared environment")}</span>
        <button data-revoke="${escape(id)}" data-template="${index}">Revoke access</button>
      </div>`,
              )
              .join("")
          : ""
      }
      ${
        local && candidates.length
          ? `<form class="pr-fields" data-share="${index}">
        <label>Share ${escape(name)} with<select id="project-target-${index}" name="target" required>
          <option value="">Choose a destination</option>
          ${candidates.map((item) => option(item.id, item.label)).join("")}
        </select></label>
        <button id="project-share-${index}">Share template</button>
      </form>`
          : ""
      }
    </article>`;
    },
  );
  return section(
    "templates",
    "Templates and sharing",
    `
    ${items.join("") || "<p>No templates in this environment.</p>"}
    ${
      author
        ? `<form id="project-template">
      <label>Template name<input id="project-template-name" name="name" ${nameInput}></label>
      <label>Template text<textarea id="project-template-text" name="text" rows="3" maxlength="512" required></textarea></label>
      <small>Use a single line of non-sensitive text up to 512 UTF-8 bytes. Sharing grants read access within this organization until revoked.</small>
      <button id="project-save-template">Save template</button>
    </form>`
        : ""
    }`,
  );
}

function adminTools(project, env, catalog, current) {
  const protectedProject = project.id === catalog.projects[0].id;
  if (project.archived)
    return '<button id="project-restore">Restore project</button>';
  return (
    section(
      "manage",
      "Manage project",
      `
      <div class="pr-row">
        <div><strong>Reviewer access</strong><small>${project.reviewer ? "Allowed" : "Restricted"} across all configured environments</small></div>
        ${protectedProject && catalog.lab ? "<span>Default project</span>" : `<button id="project-member">${project.reviewer ? "Remove reviewer" : "Add reviewer"}</button>`}
      </div>
      <form class="pr-fields" id="project-copy">
        <label>New project name<input id="project-clone-name" name="name" ${nameInput}></label>
        <button id="project-clone">Clone project</button>
      </form>
      <small>Copies local templates and limits across environments. Data, access and secrets stay separate.</small>
      ${protectedProject ? "" : current ? "<p>Switch to another project before archiving this one.</p>" : '<button class="danger" id="project-archive">Archive project</button>'}`,
    ) +
    (catalog.lab
      ? section(
          "quota",
          "Work budget",
          `
      <p>${env.used} of ${env.limit} units used · ${env.paused ? "Paused" : "Active"} in ${title(env.name)}</p>
      <form id="project-meter" class="pr-fields">
        <label>Unit limit<input id="project-limit" type="number" required min="${Math.max(1, env.used)}" max="128" value="${env.limit}"></label>
        <label class="pr-check"><input id="project-pause" type="checkbox" ${env.paused ? "checked" : ""}>Pause work</label>
        <button id="project-budget">Save budget</button>
      </form>`,
        )
      : "") +
    section(
      "secrets",
      "Secret aliases",
      `
      <p>Register names only in ${title(env.name)}. Never enter a credential or its value.</p>
      ${env.secrets.map((alias, index) => `<div class="pr-row"><code>${escape(alias)}</code><button data-alias="${index}">Remove alias</button></div>`).join("")}
      <form class="pr-fields" id="project-secret">
        <label>Alias name<input id="project-alias" name="name" ${nameInput}></label>
        <button id="project-add-alias">Add alias</button>
      </form>`,
    )
  );
}

function history(catalog) {
  return section(
    "audit",
    "Recent activity",
    catalog.audit
      .map((entry) => {
        const project = catalog.projects.find(
          (item) => item.id === entry.project,
        );
        return `<article>
      <strong>${escape(project ? project.org + " / " + project.name : entry.project)} · ${escape(entry.op)}</strong>
      <p>${escape(entry.detail)}</p>
      <small>${escape(entry.role)} · ${escape(new Date(entry.at).toLocaleString())}</small>
    </article>`;
      })
      .join("") || "<p>No activity yet.</p>",
  );
}

export function mountProjects(
  root,
  snapshot,
  request,
  switchTo,
  maySwitch = () => true,
) {
  let catalog = snapshot;
  let selected = catalog.active,
    busy = false,
    stale = false;
  document.getElementById("project-dialog")?.remove();
  const dialog = document.createElement("dialog");
  dialog.id = "project-dialog";
  dialog.setAttribute("aria-labelledby", "project-title");
  dialog.innerHTML = `
    <div class="pr-row pr-heading">
      <h2 id="project-title">Projects</h2>
      <button id="project-refresh">Refresh</button>
      <button id="project-close" aria-label="Close projects">Close</button>
    </div>
    <p id="project-message" role="status"></p>
    <p id="project-error" role="alert" tabindex="-1"></p>
    <div id="project-content"></div>`;
  document.body.append(dialog);
  const get = (id) => dialog.querySelector("#project-" + id);
  const body = get("content");
  root.innerHTML =
    '<button id="project-open" aria-haspopup="dialog" aria-controls="project-dialog"></button>';
  const open = root.firstElementChild;
  function label() {
    const active = scopes(catalog.projects).find(
      (item) => item.id === catalog.active,
    );
    open.innerHTML = active
      ? `<span><small>Project · ${escape(active.project.org)}</small><strong>${escape(active.project.name)}</strong><small>${title(active.name)}${catalog.lab ? " · Lab" : ""}</small></span>`
      : "<span>Select a project</span>";
    open.setAttribute(
      "aria-label",
      active
        ? "Switch project, " + active.project.org + ", " + active.label
        : "Select a project",
    );
  }
  label();
  function render(focus = "org", expanded = "") {
    label();
    const { projects, lab, role } = catalog;
    const author = role === "author";
    const all = scopes(projects);
    const env = all.find((item) => item.id === selected) || all[0];
    const project = env?.project;
    const active = env && env.id === catalog.active;
    const orgs = [...new Set(projects.map((item) => item.org))];
    const available = env?.available && !project.archived;
    const canSwitch = available && !active;
    body.innerHTML = `
      ${
        project
          ? `<div class="pr-fields">
        <label>Organization<select id="project-org">${orgs.map((org) => option(org, org, project.org)).join("")}</select></label>
        <label>Project<select id="project-name">${projects
          .filter((item) => item.org === project.org)
          .map((item) =>
            option(
              item.id,
              item.name + (item.archived ? " (archived)" : ""),
              project.id,
            ),
          )
          .join("")}</select></label>
        <label>Environment<select id="project-environment">${Object.keys(
          project.environments,
        )
          .map((name) => option(name, title(name), env.name))
          .join("")}</select></label>
      </div>
      <div class="pr-row pr-choice">
        <div><strong>${project.archived ? "Archived" : env.capacityReached ? "Lab at capacity" : !available ? "No local database connected" : active ? "Current environment" : lab ? "Disposable lab" : "Local database"}</strong>
        <small>${canSwitch ? "Switching discards unsaved edits and requires sign-in." : project.archived ? "Restore the project to use it again." : env.capacityReached ? "Six environments are open. Choose an open environment or start a separate disposable lab." : !available ? "Ask your operator to configure this environment." : lab ? "All environments use synthetic data." : "Local business data is read-only. Project settings are stored separately."}</small></div>
        ${canSwitch ? '<button class="primary" id="project-switch">Switch project</button>' : ""}
      </div>`
          : "<p>No projects available. Ask an author to grant access.</p>"
      }
      ${
        author
          ? section(
              "new",
              "Create project",
              `
        <form id="project-create-form">
          <div class="pr-fields">
            <label>Organization name<input id="project-new-org" name="org" ${nameInput} value="${escape(project?.org || "")}" list="project-org-list"></label>
            <datalist id="project-org-list">${orgs.map((org) => option(org, org)).join("")}</datalist>
            <label>Project name<input id="project-new-name" name="name" ${nameInput}></label>
          </div>
          <small>Enter a new organization name to create both. Start names with a letter. Use up to 40 letters, digits, underscores or hyphens.</small>
          <button class="primary" id="project-create">Create project</button>
        </form>`,
            )
          : ""
      }
      ${
        project && author
          ? adminTools(
              project,
              env,
              catalog,
              Object.values(project.environments).some(
                (item) => item.id === catalog.active,
              ),
            )
          : ""
      }
      ${project && !project.archived ? templateTools(env, all, author) : ""}
      ${author ? history(catalog) : ""}`;
    if (expanded && get(expanded)) get(expanded).parentElement.open = true;
    const set = (id, callback) => {
      const control = get(id);
      if (!control) return;
      control[control.tagName === "FORM" ? "onsubmit" : "onclick"] = (
        event,
      ) => {
        event.preventDefault();
        if (!busy && !stale) callback(control);
      };
    };
    const field = (id) => get(id).value.trim();
    function choose(id, next) {
      get(id).onchange = () => {
        selected = next().id;
        get("message").textContent = "";
        get("error").textContent = "";
        render(id);
      };
    }
    set("create-form", () =>
      send({ op: "create", org: field("new-org"), name: field("new-name") }),
    );
    const text = get("template-text");
    if (text) {
      text.oninput = () => {
        const value = text.value.trim();
        text.setCustomValidity(
          !value ||
            /[\p{C}\p{Zl}\p{Zp}]/u.test(value) ||
            new TextEncoder().encode(value).length > 512
            ? "Enter one printable line up to 512 UTF-8 bytes."
            : "",
        );
      };
    }
    if (project) {
      const id = project.id,
        scope = env.id;
      choose("org", () =>
        all.find((item) => item.project.org === field("org")),
      );
      choose("name", () =>
        all.find((item) => item.project.id === field("name")),
      );
      choose("environment", () => project.environments[field("environment")]);
      set("switch", () => {
        if (maySwitch()) send({ op: "select", scope });
      });
      set("copy", () =>
        send({ op: "clone", project: id, name: field("clone-name") }),
      );
      set("member", () => {
        if (
          !project.reviewer ||
          confirm(
            "Remove reviewer access to " +
              project.name +
              " in every environment?",
          )
        )
          send(
            { op: "member", project: id, reviewer: !project.reviewer },
            "manage",
          );
      });
      set("archive", () => {
        if (
          confirm(
            "Archive " +
              project.name +
              " and block access to all its environments?",
          )
        )
          send({ op: "archive", project: id });
      });
      set("restore", () => send({ op: "restore", project: id }));
      set("meter", () =>
        send(
          {
            op: "quota",
            scope,
            limit: get("limit").valueAsNumber,
            paused: get("pause").checked,
          },
          "quota",
        ),
      );
      set("secret", () =>
        send({ op: "secret", scope, name: field("alias") }, "secrets"),
      );
      set("template", () =>
        send(
          {
            op: "template",
            scope,
            name: field("template-name"),
            text: field("template-text"),
          },
          "templates",
        ),
      );
      for (const button of body.querySelectorAll("[data-alias]")) {
        button.onclick = () =>
          send(
            { op: "unsecret", scope, name: env.secrets[button.dataset.alias] },
            "secrets",
          );
      }
      for (const form of body.querySelectorAll("[data-share]")) {
        form.onsubmit = (event) => {
          event.preventDefault();
          send(
            {
              op: "share",
              scope,
              name: env.resources[form.dataset.share].name,
              target: form.elements.target.value,
            },
            "templates",
          );
        };
      }
      for (const button of body.querySelectorAll("[data-revoke]")) {
        button.onclick = () =>
          send(
            {
              op: "unshare",
              scope,
              name: env.resources[button.dataset.template].name,
              target: button.dataset.revoke,
            },
            "templates",
          );
      }
    }
    (get(focus) || get("close")).focus();
  }

  async function send(intent, expanded = "") {
    if (busy || (stale && intent.op)) return;
    // Keep edits during an explicit refresh. A draft never transfers
    // to a different environment or submits automatically.
    const drafts = [];
    if (!intent.op) {
      expanded = body.querySelector("details[open] summary")?.id.slice(8) || "";
      for (const field of body.querySelectorAll("input, textarea")) {
        const key = field.type === "checkbox" ? "checked" : "value";
        const initial =
          key === "checked" ? field.defaultChecked : field.defaultValue;
        if (field[key] !== initial) drafts.push([field.id, key, field[key]]);
      }
    }
    busy = true;
    get("close").disabled = Boolean(intent.op);
    body.inert = true;
    get("refresh").disabled = true;
    get("error").textContent = "";
    get("message").textContent = intent.op ? "Saving…" : "Loading projects…";
    try {
      const next = await request(
        intent.op ? { revision: catalog.revision, ...intent } : {},
      );
      if (!dialog.isConnected || !dialog.open) return;
      if (intent.op === "select") {
        await switchTo(intent.scope);
        return;
      }
      if (intent.op === "create" || intent.op === "clone") {
        const created = next.projects.find(
          (item) => !catalog.projects.some((old) => old.id === item.id),
        );
        if (created) selected = created.environments.development.id;
      }
      catalog = next;
      stale = false;
      body.inert = false;
      get("message").textContent = intent.op ? "Changes saved." : "";
      if (intent.op === "member" && !catalog.lab) {
        const change = intent.reviewer ? "granted" : "revoked";
        get("message").textContent =
          "Changes saved. Reviewer access " +
          change +
          " for all configured environments of this project.";
      }
      render(expanded || "org", expanded);
      if (
        drafts.length &&
        scopes(catalog.projects).some((item) => item.id === selected)
      ) {
        for (const [id, key, value] of drafts) {
          const field = body.querySelector("#" + id);
          if (field) {
            field[key] = value;
            field.oninput?.();
          }
        }
        get("message").textContent =
          "Draft retained. Check the latest changes before submitting.";
      }
    } catch (error) {
      if (!dialog.isConnected || !dialog.open) return;
      const invalid = error.message === "400";
      stale = !invalid;
      get("message").textContent = "";
      get("error").textContent = invalid
        ? "Check names, duplicates and limits, then try again."
        : error.message === "503" && intent.op === "select"
          ? "Could not confirm the switch. Check local database capacity and refresh before trying again."
          : error.message === "409"
            ? "Refresh to check for changes, duplicate names or limits before trying again."
            : "Could not confirm the result. Refresh to check before trying again.";
      get("error").focus();
    } finally {
      busy = false;
      body.inert = stale;
      get("refresh").disabled = false;
      get("close").disabled = false;
    }
  }
  open.onclick = () => {
    if (busy) return;
    selected = catalog.active;
    body.replaceChildren();
    dialog.showModal();
    send({});
  };
  get("refresh").onclick = () => send({});
  get("close").onclick = () => dialog.close();
  dialog.oncancel = (event) => {
    if (get("close").disabled) event.preventDefault();
  };
  dialog.onclose = () => open.focus();
}
