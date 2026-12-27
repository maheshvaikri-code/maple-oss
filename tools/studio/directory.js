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

function usersView(users, roles, org, save) {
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
    if (roles.length) {
      controls.append(
        button(
          "Assign access",
          () =>
            edit(
              save,
              "Assign access",
              subject +
                " · Changing the assignment ends current sessions. The login can use up to 63 bytes.",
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
              "Assign access",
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
    controls.append(retire(save, "user", id, subject));
    return controls;
  }

  return {
    add,
    empty: "Add a user to this organization.",
    note: roles.length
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
          " · Retirement is permanent. The name stays reserved." +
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

function rolesView(roles, users, org, save) {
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
                  " · Changes end sessions for all assigned users.",
                [access(role.access)],
                "Save access",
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

function view(data, org, save) {
  if (page === "Organizations")
    return {
      note: "Each organization manages one workspace.",
      empty: "Add an organization to set up users, teams and roles.",
      add: button(
        "Add organization",
        () =>
          edit(
            save,
            "Add organization",
            "The workspace cannot be changed later. Use letters, numbers, underscores or hyphens.",
            [
              input("Organization name", "name"),
              input("Workspace", "workspace", "", "[A-Za-z0-9_\\-]+", 100),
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
          value("Workspace", workspace),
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
                  "Workspace · " + workspace,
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
              assign: "Access assigned",
              unassign: "Access removed",
              suspend: "User suspended",
              reactivate: "User reactivated",
              revoke: "Session revoked",
              login: "Signed in",
              logout: "Signed out",
              denied: "Sign-in denied",
            }[event.action] || event.action,
          ),
          value("Actor", event.actor),
          value("Time", localTime(event.at)),
          value("Target", element("code", "", event.target)),
        ),
      ),
    };
  if (!org)
    return {
      note: "Set up a workspace first.",
      rows: [],
      empty: "Go to Organizations to add your first organization.",
    };
  const inScope = (record) => record.org === org.id;
  const users = data.users.filter(inScope);
  const roles = data.roles.filter(inScope);
  if (page === "Users") return usersView(users, roles, org, save);
  if (page === "Roles") return rolesView(roles, users, org, save);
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
  $("#role").textContent = data.role;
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
    "Security history",
  ]) {
    if (name === "Organizations" || name === "Sessions")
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
  const noun = page === "Security history" ? "events" : page.toLowerCase();
  const count =
    rows.length + " " + (rows.length === 1 ? noun.slice(0, -1) : noun);
  const head = element("div", "head", element("h2", "", count));
  if (org && page !== "Organizations" && page !== "Security history") {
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
  main.replaceChildren(title, panel);
  restore(focused);
}
