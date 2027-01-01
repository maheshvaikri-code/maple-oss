const $ = (selector) => document.querySelector(selector);
const main = $("#main");
const dialog = $("dialog");
let page = "Organizations";
let organization = "";

function element(tag, cls, ...children) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...children);
  return node;
}

const text = (value) => element("p", "", value);
const value = (label, content) =>
  element("div", "", element("small", "", label), element("bdi", "", content));
const identity = (name, id) =>
  element(
    "div",
    "directory-id",
    element("bdi", "", name),
    element("code", "", id),
  );
const row = (...cells) => element("li", "directory-row", ...cells);
const actions = (...items) => element("div", "actions", ...items);
const localTime = (epoch) => new Date(epoch * 1000).toLocaleString();

function button(label, click, cls = "", id = "") {
  const node = element("button", cls, label);
  node.type = "button";
  node.dataset.directory = label + "/" + id;
  node.onclick = click;
  return node;
}

function restore(key) {
  if (!key) return;
  const target = Array.from(document.querySelectorAll("[data-directory]")).find(
    (node) => node.dataset.directory === key,
  );
  (target || main).focus({ preventScroll: true });
}

function input(
  label,
  name,
  initial = "",
  pattern = ".*\\S.*",
  maxLength = 128,
) {
  const node = Object.assign(document.createElement("input"), {
    name,
    value: initial,
    pattern,
    maxLength,
    required: true,
    spellcheck: false,
  });
  return element("label", "", label, node);
}

function check(label, name, checked, id = "on") {
  const node = Object.assign(document.createElement("input"), {
    name,
    checked,
    type: "checkbox",
    value: id,
  });
  return element("label", "directory-check", node, label);
}

function select(name, options, selected) {
  const node = document.createElement("select");
  node.name = name;
  node.required = true;
  for (const [id, label] of options)
    node.add(new Option(label, id, false, id === selected));
  return node;
}

function access(initial = "read") {
  return element(
    "label",
    "",
    "Maximum access",
    select(
      "access",
      [
        ["read", "Read only"],
        ["author", "Author"],
        ["reviewer", "Reviewer"],
      ],
      initial,
    ),
  );
}

// Keep the reviewed snapshot and draft together until the server confirms the write.
function edit(
  save,
  title,
  description,
  fields,
  submitLabel,
  command,
  danger = false,
) {
  const opener = document.activeElement?.dataset.directory;
  const form = element("form", "directory-form");
  form.autocomplete = "off";
  form.method = "post";
  const heading = element("h2", "", title);
  heading.id = "dialogTitle";
  if (fields.some((field) => field.classList.contains("directory-review"))) {
    heading.tabIndex = -1;
    heading.autofocus = true;
  }
  const help = text(description);
  help.id = "directoryHelp";
  const error = element("p", "error");
  error.id = "directoryError";
  error.setAttribute("role", "alert");
  const cancel = button("Cancel", () => dialog.close());
  const submit = element("button", danger ? "danger" : "primary", submitLabel);
  submit.type = "submit";
  const controls = element("fieldset", "", ...fields, actions(cancel, submit));
  const progress = text("");
  progress.setAttribute("role", "status");
  form.append(heading, help, controls, progress, error);
  for (const field of form.querySelectorAll("input,select"))
    field.setAttribute("aria-describedby", error.id);
  dialog.setAttribute("aria-describedby", help.id);
  dialog.replaceChildren(form);
  dialog.oncancel = (event) => {
    if (controls.disabled) event.preventDefault();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (controls.disabled) return;
    const change = command(new FormData(form));
    controls.disabled = true;
    error.textContent = "";
    progress.textContent = "Saving…";
    try {
      await save(change);
      dialog.close();
      restore(opener);
    } catch (failure) {
      controls.disabled = false;
      progress.textContent = "";
      error.textContent = failure.message;
      submit.focus();
    }
  };
  dialog.showModal();
  dialog.scrollTop = 0;
}

function usersView(users, roles, org, save, shared, emergency) {
  const assigned = new Map(roles.map((role) => [role.id, role.name]));
  const add = button(
    "Add user",
    () =>
      edit(
        save,
        "Add user",
        org.name +
          " · New users start without access. Begin the username with a letter or digit. You can also use periods, underscores, @ and hyphens.",
        [
          input(
            "Username",
            "username",
            "",
            "[A-Za-z0-9][A-Za-z0-9_.@\\-]{0,127}",
          ),
          check("Active", "active", true),
        ],
        "Add user",
        (form) => ({
          op: "user",
          org: org.id,
          username: form.get("username").trim(),
          active: form.has("active"),
        }),
      ),
    "primary",
  );

  function userActions({ id, username, active, operator, role }) {
    const subject = username + " · " + org.name;
    const controls = actions();
    if (!emergency && roles.length) {
      controls.append(
        button(
          "Assign access",
          () =>
            edit(
              save,
              "Assign access",
              subject +
                (shared
                  ? " · Another administrator must approve this assignment. Approval ends current sessions. The login can use up to 63 bytes."
                  : " · Changing the assignment ends current sessions. The login can use up to 63 bytes."),
              [
                input("PostgreSQL login", "operator", operator, ".*\\S.*", 63),
                element(
                  "label",
                  "",
                  "Role",
                  select(
                    "role",
                    [
                      ["", "Choose a role"],
                      ...roles.map((r) => [r.id, r.name + " · " + r.access]),
                    ],
                    role,
                  ),
                ),
              ],
              shared ? "Request approval" : "Assign access",
              (form) => ({
                op: "assign",
                id,
                operator: form.get("operator").trim(),
                role: form.get("role"),
              }),
            ),
          "",
          id,
        ),
      );
    }
    if (role)
      controls.append(
        button(
          "Remove access",
          () =>
            edit(
              save,
              "Remove access",
              subject +
                " · This ends current sessions and clears the login and role.",
              [],
              "Remove access",
              () => ({ op: "assign", id, operator: "", role: "" }),
              true,
            ),
          "",
          id,
        ),
      );
    if (emergency && !active) return controls;
    const verb = active ? "Suspend" : "Reactivate";
    controls.append(
      button(
        verb,
        () =>
          edit(
            save,
            verb + " user",
            subject +
              (active
                ? " · This ends current sessions and blocks sign-in."
                : " · The user can sign in again if assigned access."),
            [],
            verb + " user",
            () => ({ op: "active", id, active: !active }),
            active,
          ),
        "",
        id,
      ),
    );
    if (!emergency) controls.append(retire(save, "user", id, subject));
    return controls;
  }

  return {
    add: emergency ? null : add,
    empty: emergency ? "No users in this organization." : "Add a user to this organization.",
    note: emergency
      ? "Suspend a user to end their sessions, or remove access to clear their assignment."
      : roles.length
      ? "Each user can have one role and one PostgreSQL login."
      : "Create a role in Roles before assigning access.",
    rows: users.map((user) =>
      row(
        identity(user.username, user.id),
        element(
          "span",
          "chip " + (user.retired || !user.active ? "amber" : "good"),
          user.retired ? "Retired" : user.active ? "Active" : "Suspended",
        ),
        value("Role", assigned.get(user.role) || "Unassigned"),
        value("Login", user.operator || "Unassigned"),
        user.retired ? actions() : userActions(user),
      ),
    ),
  };
}

function retire(save, type, id, subject) {
  return button(
    "Retire",
    () =>
      edit(
        save,
        "Retire " + type,
        subject +
          " · Retirement is permanent. The name stays reserved while the record is retained." +
          (type === "user" ? " This also ends current sessions." : ""),
        [],
        "Retire " + type,
        () => ({ op: "retire", id }),
        true,
      ),
    "error",
    id,
  );
}

function teamsView(teams, users, org, save) {
  const available = users.filter((user) => !user.retired);
  function members(team) {
    const selected = new Set(team?.members);
    const fields = element(
      "fieldset",
      "directory-members",
      element("legend", "", "Members"),
    );
    for (const user of available)
      fields.append(
        check(user.username, "members", selected.has(user.id), user.id),
      );
    if (!available.length)
      fields.append(text("Add users to this organization to choose members."));
    const title = team ? "Edit members" : "Add team";
    edit(
      save,
      title,
      team ? team.name + " · " + org.name : org.name,
      team ? [fields] : [input("Team name", "name"), fields],
      team ? "Save members" : title,
      (form) => ({
        ...(team
          ? { op: "members", id: team.id }
          : { op: "team", org: org.id, name: form.get("name").trim() }),
        members: form.getAll("members"),
      }),
    );
  }
  return {
    note: "Team membership does not grant access.",
    empty: "Add a team to group users in this organization.",
    add: button("Add team", () => members(), "primary"),
    rows: teams.map((team) =>
      row(
        identity(team.name, team.id),
        value("Members", team.members.length),
        team.retired
          ? "Retired"
          : actions(
              button("Edit members", () => members(team), "", team.id),
              retire(save, "team", team.id, team.name + " · " + org.name),
            ),
      ),
    ),
  };
}

function rolesView(roles, users, org, save, shared) {
  return {
    note: "Roles limit the permissions of the PostgreSQL login.",
    empty: "Add a role, then assign it in Users.",
    add: button(
      "Add role",
      () =>
        edit(
          save,
          "Add role",
          org.name,
          [input("Role name", "name"), access()],
          "Add role",
          (form) => ({
            op: "role",
            org: org.id,
            name: form.get("name").trim(),
            access: form.get("access"),
          }),
        ),
      "primary",
    ),
    rows: roles.map((role) =>
      row(
        identity(role.name, role.id),
        value("Maximum access", role.access),
        value(
          "Assigned users",
          users.filter((user) => user.role === role.id).length,
        ),
        actions(
          button(
            "Edit access",
            () =>
              edit(
                save,
                "Edit access",
                role.name +
                  " · " +
                  org.name +
                  (shared
                    ? " · Another administrator must approve this change. Approval ends sessions for all assigned users."
                    : " · Changes end sessions for all assigned users."),
                [access(role.access)],
                shared ? "Request approval" : "Save access",
                (form) => ({
                  op: "access",
                  id: role.id,
                  access: form.get("access"),
                }),
              ),
            "",
            role.id,
          ),
        ),
      ),
    ),
  };
}

function approvalsView(data, save) {
  const index = (items) => new Map(items.map((item) => [item.id, item]));
  const users = index(data.users);
  const roles = index(data.roles);
  const orgs = index(data.organizations);

  function requestRow({ id, actor, expires, command }) {
    const assign = command.op === "assign";
    const target = (assign ? users : roles).get(command.id);
    const org = orgs.get(target?.org);
    const role = roles.get(command.role);
    if (!org || target.retired || (assign && role?.org !== org.id))
      return row(identity("Request unavailable", id), "Refresh to review.");

    const details = () => [
      element(
        "div",
        "",
        value(assign ? "User" : "Role", assign ? target.username : target.name),
        value("Organization", org.name),
        value("Project", org.workspace),
      ),
      assign
        ? element(
            "div",
            "",
            value("Current role", roles.get(target.role)?.name || "Unassigned"),
            value("Current login", target.operator || "Unassigned"),
          )
        : value("Current access", target.access),
      assign
        ? element(
            "div",
            "",
            value("Requested role", role.name),
            value("Maximum access", role.access),
            value("Requested login", command.operator),
          )
        : value("Requested access", command.access),
      element(
        "div",
        "",
        value("Requested by", actor),
        value("Expires", localTime(expires)),
      ),
    ];

    function decide(approve) {
      const title = approve ? "Approve request" : "Reject request";
      const impact = assign
        ? "This applies the assignment and ends the user’s current sessions."
        : "This changes the role and ends sessions for all assigned users.";
      edit(
        save,
        title,
        approve
          ? impact +
              " Approval invalidates all other pending requests across organizations."
          : "This closes the request and leaves access unchanged.",
        [element("div", "directory-review", ...details())],
        title,
        () => ({ op: approve ? "approve" : "reject", id }),
        !approve,
      );
    }

    const controls = actions();
    if (expires * 1000 <= Date.now()) controls.append("Expired");
    else if (actor === data.administrator)
      controls.append("Awaiting another administrator");
    else
      controls.append(
        button("Reject", () => decide(false), "", id),
        button("Approve", () => decide(true), "primary", id),
      );
    return element(
      "li",
      "directory-row directory-request",
      ...details(),
      controls,
    );
  }

  return {
    note: "You can review requests from other administrators across all organizations. Times are local.",
    empty: "No pending requests.",
    rows: data.approvals.map(requestRow),
  };
}

function view(data, org, save) {
  if (page === "Approvals") return approvalsView(data, save);
  if (page === "Organizations")
    return {
      note: "This directory binds each organization to one project.",
      empty: "Add an organization to set up users, teams and roles.",
      add: button(
        "Add organization",
        () =>
          edit(
            save,
            "Add organization",
            "The project cannot be changed later. Use letters, numbers, underscores or hyphens.",
            [
              input("Organization name", "name"),
              input("Project", "workspace", "", "[A-Za-z0-9_\\-]+", 100),
            ],
            "Add organization",
            (form) => ({
              op: "organization",
              workspace: form.get("workspace").trim(),
              name: form.get("name").trim(),
            }),
          ),
        "primary",
      ),
      rows: data.organizations.map(({ name, workspace, id }) =>
        row(
          identity(name, id),
          value("Project", workspace),
          value(
            "Users",
            data.users.filter((user) => user.org === id && !user.retired)
              .length,
          ),
          actions(
            button(
              "Rename",
              () =>
                edit(
                  save,
                  "Rename organization",
                  "Project · " + workspace,
                  [input("Organization name", "name", name)],
                  "Rename organization",
                  (form) => ({
                    op: "rename",
                    id,
                    name: form.get("name").trim(),
                  }),
                ),
              "",
              id,
            ),
          ),
        ),
      ),
    };
  if (page === "Security history")
    return {
      note: "Latest 200 events across all organizations. Times are local.",
      empty: "No security events recorded.",
      rows: data.audit.map((event) =>
        row(
          element(
            "strong",
            "",
            {
              organization: "Organization added",
              rename: "Organization renamed",
              user: "User added",
              team: "Team added",
              members: "Membership updated",
              role: "Role added",
              access_read: "Role limited to read only",
              access_author: "Author access set",
              access_reviewer: "Reviewer access set",
              retire: "Account or team retired",
              request_assign: "Assignment requested",
              request_access: "Role change requested",
              approve: "Request approved",
              reject: "Request rejected",
              prune: "Retention policy applied",
              restore: "Directory restored",
              assign: "Access assigned",
              unassign: "Access removed",
              suspend: "User suspended",
              reactivate: "User reactivated",
              revoke: "Session revoked",
              login: "Signed in",
              logout: "Signed out",
              register_admin: "Administrator enrolled",
              register_emergency: "Emergency access issued",
              revoke_admin: "Administrator revoked",
              rotate: "Directory key rotated",
              recovery_reset: "Restored access cleared",
              denied: "Sign-in denied",
            }[event.action] || event.action,
          ),
          value("Actor", event.actor),
          value("Time", localTime(event.at)),
          value("Target", element("code", "", event.target)),
        ),
      ),
    };
  if (!org && data.emergencyUntil)
    return { note: "No workspaces configured.", rows: [], empty: "Contact an administrator." };
  if (!org)
    return {
      note: "Set up a project first.",
      rows: [],
      empty: "Go to Organizations to add your first organization.",
    };
  const inScope = (record) => record.org === org.id;
  const users = data.users.filter(inScope);
  const roles = data.roles.filter(inScope);
  if (page === "Users")
    return usersView(users, roles, org, save, data.administrator, data.emergencyUntil);
  if (page === "Roles")
    return rolesView(roles, users, org, save, data.administrator);
  if (page === "Teams")
    return teamsView(data.teams.filter(inScope), users, org, save);
  const names = new Map(users.map((user) => [user.id, user.username]));
  return {
    note: "Active operator sessions. Times are local.",
    empty: "No active sessions for this organization.",
    rows: data.sessions
      .filter((s) => names.has(s.user))
      .map((session) =>
        row(
          identity(names.get(session.user), session.id),
          value("Started", localTime(session.created)),
          value("Expires", localTime(session.expires)),
          actions(
            button(
              "Revoke",
              () =>
                edit(
                  save,
                  "Revoke session",
                  names.get(session.user) +
                    " · " +
                    org.name +
                    " · This session will lose access immediately.",
                  [element("code", "", session.id)],
                  "Revoke session",
                  () => ({ op: "revoke", id: session.id }),
                  true,
                ),
              "danger",
              session.id,
            ),
          ),
        ),
      ),
  };
}

/** Render an administrator snapshot. save resolves after the refreshed snapshot renders. */
export function renderDirectory(data, save) {
  const focused = document.activeElement?.dataset.directory;
  const org =
    data.organizations.find((item) => item.id === organization) ||
    data.organizations[0];
  organization = org?.id;
  $(".scope small").textContent = "Administration";
  $("#workspace").textContent = data.workspace;
  $("#role").textContent = data.administrator || data.role;
  $("#role").classList.toggle("directory-admin", Boolean(data.administrator));
  const emergency = data.emergencyUntil;
  const allowed = ["Users", "Sessions", "Security history"];
  if (emergency && !allowed.includes(page)) page = "Users";
  if (!data.administrator && page === "Approvals") page = "Organizations";
  $("#initial").hidden = true;
  $("#tenant").textContent = data.tenant;
  $("#section").textContent = page;
  const nav = $("nav");
  nav.replaceChildren();
  for (const name of [
    "Organizations",
    "Users",
    "Teams",
    "Roles",
    "Sessions",
    ...(data.administrator ? ["Approvals"] : []),
    "Security history",
  ]) {
    if (emergency && !allowed.includes(name)) continue;
    if (name === "Organizations" || name === "Sessions" || (emergency && name === "Users"))
      nav.append(
        element("h2", "", name === "Sessions" ? "Security" : "Manage"),
      );
    const item = button(name, () => {
      page = name;
      renderDirectory(data, save);
      main.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    });
    if (name === page) item.setAttribute("aria-current", "page");
    if (name === "Approvals" && data.approvals.length) {
      const badge = element("span", "count", data.approvals.length);
      badge.setAttribute("aria-hidden", "true");
      item.append(badge);
    }
    nav.append(item);
  }
  const { note, rows, add, empty } = view(data, org, save);
  const title = element(
    "div",
    "title",
    element("div", "", element("h1", "", page), text(note)),
  );
  if (add) title.append(add);
  const panel = element("section", "panel directory");
  const noun =
    { "Security history": "events", Approvals: "pending requests" }[page] ||
    page.toLowerCase();
  const count =
    rows.length + " " + (rows.length === 1 ? noun.slice(0, -1) : noun);
  const head = element("div", "head", element("h2", "", count));
  if (org && ["Users", "Teams", "Roles", "Sessions"].includes(page)) {
    const scope = select(
      "org",
      data.organizations.map((o) => [o.id, o.name + " · " + o.workspace]),
      org.id,
    );
    scope.id = "directoryOrg";
    scope.dataset.directory = "scope";
    scope.onchange = () => {
      organization = scope.value;
      renderDirectory(data, save);
    };
    head.append(element("label", "", "Organization", scope));
  }
  panel.append(
    head,
    rows.length ? element("ul", "", ...rows) : element("p", "pad", empty),
  );
  main.replaceChildren(title);
  if (emergency)
    main.append(
      element(
        "p",
        "notice directory-warning",
        element("strong", "", "Emergency access"),
        "Ends " + localTime(emergency) + " local time. You can only suspend users, remove access and revoke sessions.",
      ),
    );
  if (
    data.approvals?.length &&
    ["Organizations", "Users", "Roles", "Teams"].includes(page)
  )
    main.append(
      element(
        "p",
        "notice directory-warning",
        "Saving changes here invalidates pending requests across all organizations. Submitting a new request keeps existing requests open.",
      ),
    );
  main.append(panel);
  restore(focused);
}

// Workspace views receive only the signed-in projection, never directory commands.
function reviewPanel(root, title, description, ...children) {
  root.replaceChildren(
    element(
      "section",
      "panel scope-review",
      element(
        "div",
        "head",
        element("div", "", element("h2", "", title), text(description)),
      ),
      ...children,
    ),
  );
}

function openRecord(label, action) {
  const node = element("button", "", label);
  node.type = "button";
  node.dataset.action = action;
  return node;
}

function facts(...entries) {
  return element(
    "div",
    "scope-facts",
    ...entries.map(([name, detail]) => value(name, detail)),
  );
}

function records(root, title, description, filterName, groups, items) {
  const filter = select(
    "group",
    [["", "All"], ...groups.map((g) => [g, g])],
    "",
  );
  filter.required = false;
  const find = Object.assign(document.createElement("input"), {
    type: "search",
    maxLength: 128,
  });
  const list = element("ul", "");
  const count = element("p", "");
  count.role = "status";
  function update() {
    const term = find.value.trim().toLowerCase();
    const matches = items.filter(
      ({ group, name, detail }) =>
        (!filter.value || filter.value === group) &&
        [group, name, detail].some((s) => s.toLowerCase().includes(term)),
    );
    count.textContent = matches.length + " of " + items.length + " records";
    list.replaceChildren(
      ...matches.map(({ name, group, detail, action }) =>
        element(
          "li",
          "scope-record",
          element("div", "", element("strong", "", name), text(detail)),
          element("bdi", "", group),
          ...(action ? [action] : []),
        ),
      ),
    );
    if (!matches.length)
      list.append(
        element(
          "li",
          "scope-record",
          items.length
            ? "No matches. Change the filters."
            : "No records in this sample.",
        ),
      );
  }
  filter.onchange = find.oninput = update;
  reviewPanel(
    root,
    title,
    description,
    element(
      "div",
      "scope-filters",
      element("label", "", filterName, filter),
      element("label", "", "Search records", find),
      count,
    ),
    list,
  );
  update();
}

function notifications(root, d) {
  const items = [];
  d.changes.forEach((c, i) => {
    if (c.status === "pending")
      items.push({
        group: "Policy review",
        name: c.author + " · " + c.id,
        detail:
          "Base v" +
          c.base +
          (c.base !== d.version
            ? " · Stale proposal"
            : " · Awaiting independent review"),
        action: openRecord("Inspect proposal", "inspect:" + i),
      });
  });
  d.runs.forEach((r, i) => {
    if (
      ["failed", "needs_reconciliation", "awaiting_approval"].includes(r.state)
    )
      items.push({
        group: "Workflow",
        name: r.workflow + " · " + r.id,
        detail: r.state.replaceAll("_", " ") + " · " + r.created,
        action: openRecord("Inspect run", "run:" + i),
      });
  });
  d.agents.forEach((a, i) => {
    if (!a.active)
      items.push({
        group: "Lease",
        name: a.id,
        detail: "Expired lease · " + a.capabilities.join(", "),
        action: openRecord("Assigned runs", "assigned:" + i),
      });
  });
  records(
    root,
    "Needs attention",
    "Up to 100 retained proposals, 50 recent runs and 100 agent registrations.",
    "Source",
    ["Policy review", "Workflow", "Lease"],
    items,
  );
}

function grants(root, d) {
  records(
    root,
    "Published grants",
    "Your project role is " +
      d.role +
      ". Directory membership changes require a separate administrator session.",
    "Grant role",
    [...new Set(d.grants.map((g) => g.role))],
    d.grants.map((g) => {
      const rules = d.rules.filter(
        (r) => r.role === g.role && r.purpose === g.purpose,
      );
      const expires = g.expires_at * 1000;
      return {
        group: g.role,
        name: g.subject + " · " + g.client_id,
        detail: [
          g.purpose,
          g.clearance,
          expires <= Date.now()
            ? "Expired"
            : expires > 8640000000000000
              ? "Expiry beyond date range"
              : "Expires " + localTime(g.expires_at),
          "Same role and purpose: " +
            (rules
              .map(
                (r) =>
                  r.method + " /" + r.path.join("/") + " (" + r.scope + ")",
              )
              .join(", ") || "no rules"),
        ].join(" · "),
      };
    }),
  );
}

const features = [
  ["control", "Cluster monitoring", "Fleet health and infrastructure history"],
  [
    "labReview",
    "Workflow review",
    "Inspect workflow decisions with a review credential",
  ],
  [
    "labSubmissions",
    "Governed submissions",
    "Inspect submitted drafts before independent review",
  ],
  [
    "labConnect",
    "Connector changes",
    "Review connector configuration in the local lab",
  ],
];

function liveCheck(root, title, description, summary, label, read) {
  const result = element("div", "");
  const status = element("p", "");
  status.role = "status";
  const run = button(
    label,
    async () => {
      if (run.ariaDisabled === "true") return;
      run.ariaDisabled = "true";
      status.textContent = "Checking…";
      try {
        const output = await read();
        if (!root.isConnected || !root.contains(result)) return;
        result.replaceChildren(output);
        status.textContent = "Checked at " + new Date().toLocaleTimeString();
      } catch {
        status.textContent =
          "Check failed. " +
          (result.childElementCount ? "Previous result shown. " : "") +
          "Check the connection and try again.";
      } finally {
        run.ariaDisabled = "false";
      }
    },
    "primary",
  );
  reviewPanel(
    root,
    title,
    description,
    summary,
    element("div", "foot", run, status),
    result,
  );
}

const labFeatures = [
  [
    "scheduling",
    "Scheduling",
    "Worker pool changes, virtual schedules and job placement",
  ],
  [
    "applications",
    "Applications",
    "Individual application runs and the cross-application exercise",
  ],
  [
    "staging",
    "Staging",
    "Staged deployments and smoke tests. Revert remains available.",
  ],
];

function labControls(root, scope, api) {
  const status = element("p", "", "Reading local lab settings…");
  status.role = "status";
  const rows = element("div", "");
  const panel = element(
    "section",
    "panel lab-features",
    element(
      "div",
      "head",
      element("div", "", element("h2", "", "Local lab features"), status),
    ),
    rows,
  );
  root.prepend(panel);

  function display(features, revision) {
    rows.replaceChildren(
      ...labFeatures.map(([name, title, description]) => {
        const enabled = features[name];
        const action = (enabled ? "Disable " : "Enable ") + title.toLowerCase();
        const change = button(action, () => {
          if (
            !confirm(
              action +
                " for " +
                scope.tenant +
                " / " +
                scope.workspace +
                "?\n" +
                description +
                "\nThis affects only the disposable lab.",
            )
          )
            return;
          void load({
            op: "feature",
            revision,
            fields: { name, enabled: !enabled },
          });
        });
        change.dataset.feature = name;
        return element(
          "div",
          "scope-record",
          element("div", "", element("strong", "", title), text(description)),
          element(
            "span",
            "chip " + (enabled ? "good" : "amber"),
            enabled ? "Enabled" : "Disabled",
          ),
          change,
        );
      }),
    );
  }

  async function load(command) {
    if (panel.ariaBusy === "true") return;
    panel.ariaBusy = "true";
    if (command) {
      rows.inert = true;
      status.textContent = "Updating local lab settings…";
    }
    try {
      const result = await api("ecosystem", command || {});
      if (!panel.isConnected) return;
      if (
        ["tenant", "workspace", "role"].some(
          (key) => scope[key] !== result[key],
        )
      )
        throw Error("scope");
      const features = result.controls?.features;
      if (!command && (!result.lab || !features)) {
        panel.remove();
        return;
      }
      const revision = result.revision;
      if (
        result.lab !== true ||
        !Number.isSafeInteger(revision) ||
        revision < 0 ||
        !labFeatures.every(([key]) => typeof features?.[key] === "boolean") ||
        (command &&
          (revision !== command.revision + 1 ||
            features[command.fields.name] !== command.fields.enabled))
      )
        throw Error("unconfirmed");
      display(features, revision);
      status.textContent =
        (command ? "Saved · " : "") +
        "Revision " +
        revision +
        " · Disposable project only";
      rows.inert = false;
      if (command)
        rows
          .querySelector('[data-feature="' + command.fields.name + '"]')
          .focus({ preventScroll: true });
    } catch (error) {
      if (!panel.isConnected) return;
      rows.replaceChildren();
      status.textContent =
        (error.message === "409"
          ? "Change refused. The revision or lab limits may have changed."
          : command
            ? "Could not confirm the change. It may have been applied."
            : "Could not read the lab settings.") +
        " Refresh to check the current settings.";
      if (command) {
        status.tabIndex = -1;
        status.focus({ preventScroll: true });
      }
    } finally {
      panel.removeAttribute("aria-busy");
    }
  }
  void load();
}

export function mountContext(root, data, mode, label, api) {
  const d = data;
  const method =
    {
      key: "Session key",
      local: "Password and authenticator",
      oidc: "OpenID Connect",
    }[mode] || "Unknown";
  const scope = d.tenant + " / " + d.workspace;
  switch (label) {
    case "Notifications":
      return notifications(root, d);
    case "Users & Roles":
      return grants(root, d);
    case "Organizations":
      return records(
        root,
        scope,
        "Retained decisions, up to 100 agents and 50 recent runs. Directory changes require a separate administrator session.",
        "Source",
        ["Tenant policy", "Project agents", "Project workflows"],
        [
          ...Object.entries(d.nodes).map(([name, n]) => ({
            name,
            group: "Tenant policy",
            detail: n.allowed + " allowed · " + n.denied + " denied",
          })),
          ...d.agents.map((a, i) => ({
            name: a.id,
            group: "Project agents",
            detail:
              (a.active ? "Active" : "Expired") +
              " · " +
              a.capabilities.join(", "),
            action: openRecord("Assigned runs", "assigned:" + i),
          })),
          ...d.runs.map((r, i) => ({
            name: r.workflow,
            group: "Project workflows",
            detail: r.state + " · " + r.id,
            action: openRecord("Inspect run", "run:" + i),
          })),
        ],
      );
    case "Feature Controls":
      records(
        root,
        "Host attachments",
        "Read only · " +
          d.role +
          ". Attachments do not grant permission to make changes.",
        "Availability",
        ["Attached", "Unavailable"],
        features.map(([key, name, detail]) => ({
          name,
          detail,
          group: d[key] ? "Attached" : "Unavailable",
        })),
      );
      if (mode === "key" && d.role === "author") labControls(root, d, api);
      return;
    case "Infrastructure":
      return liveCheck(
        root,
        "Project sources",
        "No cluster controller attached. Check runtime, policy and observation sources for " +
          scope +
          ".",
        facts(
          ["Registered agents in sample", d.agents.length],
          ["Active leases in sample", d.agents.filter((a) => a.active).length],
        ),
        "Sample sources",
        async () => {
          const sample = await api("operations");
          return facts(
            ...sample.sources.map((s) => [
              s.name,
              [
                s.status,
                s.latency_ms == null
                  ? "Latency unavailable"
                  : s.latency_ms + " ms",
                s.retries + " retries",
              ].join(" · "),
            ]),
          );
        },
      );
    case "Authentication":
      return liveCheck(
        root,
        "Current session",
        "Verify access with a fresh project read. Use End session to sign out.",
        facts(
          ["Sign-in method", method],
          ["Effective role", d.role],
          ["Service origin", location.origin],
        ),
        "Verify session",
        async () => {
          const next = await api("snapshot");
          return facts([
            "Authenticated read",
            next.role === d.role &&
            next.tenant === d.tenant &&
            next.workspace === d.workspace
              ? "Confirmed · " + scope + " · " + d.role
              : "Access changed. Refresh before continuing.",
          ]);
        },
      );
    case "Environments": {
      const profile = (s) => [
        ["Organization", s.tenant],
        ["Project", s.workspace],
        ["Role", s.role],
        ["Policy version", s.version],
        ...(s.productionRuntime
          ? [["productionRuntime", "Registered execution"], ["control", "Cluster monitoring"]]
          : features).map(([key, name]) => [
          name,
          s[key] ? "Attached" : "Unavailable",
        ]),
      ];
      const baseline = profile(d);
      return liveCheck(
        root,
        "Connected environment",
        location.origin +
          " · " +
          method +
          " · Compare this snapshot with the same host.",
        facts(...baseline),
        "Check for changes",
        async () => {
          const changes = profile(await api("snapshot")).flatMap(
            ([key, current], i) =>
              current === baseline[i][1]
                ? []
                : [[key, baseline[i][1] + " → " + current]],
          );
          return changes.length
            ? facts(...changes)
            : facts(["Comparison", "No changes in the listed settings."]);
        },
      );
    }
  }
}

function guardrails(root, d) {
  const rule = select(
    "operation",
    d.rules.map((r, i) => [
      String(i),
      r.method +
        " /" +
        r.path.join("/") +
        " · " +
        r.scope +
        " · " +
        r.role +
        " · " +
        r.purpose,
    ]),
    "0",
  );
  const horizon = select(
    "horizon",
    [
      ["0", "Now"],
      ["7", "In 7 days"],
      ["30", "In 30 days"],
    ],
    "0",
  );
  const result = element("div", "");
  result.setAttribute("aria-live", "polite");
  function compare() {
    const r = d.rules[rule.selectedIndex];
    if (!r)
      return result.replaceChildren(
        element("p", "pad", "No published rules to check."),
      );
    const now = Date.now() / 1000;
    const cutoff = now + Number(horizon.value) * 86400;
    const levels = ["public", "internal", "confidential", "restricted"];
    const matches = d.grants.filter(
      (g) => g.role === r.role && g.purpose === r.purpose,
    );
    result.replaceChildren(
      facts(
        ["Operation", r.method + " /" + r.path.join("/")],
        ["Scope", r.scope],
        ["Classification", r.classification],
        [r.role + " · " + r.purpose, matches.length + " matching grants"],
      ),
      ...matches.map((g) =>
        element(
          "div",
          "scope-record",
          element("strong", "", g.subject + " · " + g.client_id),
          element(
            "span",
            "",
            g.expires_at <= now
              ? "Expired"
              : g.expires_at <= cutoff
                ? "Expires before check date"
                : levels.indexOf(g.clearance) < levels.indexOf(r.classification)
                  ? "Insufficient clearance"
                  : "Meets clearance",
          ),
        ),
      ),
    );
  }
  rule.onchange = horizon.onchange = compare;
  rule.disabled = !d.rules.length;
  reviewPanel(
    root,
    "Check grant coverage",
    "Published v" +
      d.version +
      " only. Matching grants still require runtime authorization.",
    element(
      "div",
      "scope-filters",
      element("label", "", "Operation rule", rule),
      element("label", "", "Check coverage", horizon),
    ),
    result,
  );
  compare();
}

export function mountAssurance(root, data, label, api) {
  const d = data;
  if (label === "Guardrails") return guardrails(root, d);
  if (label === "Compliance") {
    const now = Date.now() / 1000;
    const items = d.grants.map((g) => ({
      name: g.subject + " · " + g.client_id,
      group:
        g.expires_at <= now
          ? "Expired"
          : g.expires_at - now <= 7 * 86400
            ? "Due within 7 days"
            : "Later",
      detail:
        g.role +
        " · " +
        g.purpose +
        " · " +
        (g.expires_at > 8640000000000
          ? "Expiry beyond date range"
          : localTime(g.expires_at)),
    }));
    for (const change of d.changes)
      if (change.status === "pending" && change.base !== d.version)
        items.push({
          group: "Stale proposal",
          name: change.id,
          detail:
            change.author +
            " · Base v" +
            change.base +
            " · Published v" +
            d.version,
        });
    return records(
      root,
      "Review deadlines",
      "Published grants and stale pending proposals for " +
        d.tenant +
        ". Local clock at page load. This check cannot certify compliance.",
      "Review window",
      ["Expired", "Due within 7 days", "Later", "Stale proposal"],
      items,
    );
  }
  if (label === "Audit Logs") {
    const entries = Object.entries(d.nodes);
    const node = select(
      "node",
      [["", "All nodes"], ...entries.map(([name]) => [name, name])],
      "",
    );
    const result = element("div", "");
    result.setAttribute("aria-live", "polite");
    function summarize() {
      const rows = entries.filter(
        ([name]) => !node.value || node.value === name,
      );
      const allowed = rows.reduce((sum, [, r]) => sum + r.allowed, 0);
      const denied = rows.reduce((sum, [, r]) => sum + r.denied, 0);
      const total = allowed + denied;
      result.replaceChildren(
        rows.length
          ? facts(
              ["Allowed", allowed],
              ["Denied", denied],
              ["Decisions", total],
              [
                "Denial rate",
                total
                  ? ((100 * denied) / total).toFixed(2) + "%"
                  : "No decisions",
              ],
            )
          : element("p", "pad", "No retained decisions."),
      );
    }
    node.required = false;
    node.onchange = summarize;
    reviewPanel(
      root,
      "Analyze denials",
      "Retained tenant decisions. The export below always includes all nodes.",
      element("label", "scope-filters", "Policy node", node),
      result,
    );
    summarize();
  }
}
