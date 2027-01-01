# Studio projects

Open the selector directly under the MAPLE logo. The top line names the organization, the middle line identifies your project and the bottom line shows the environment. **Applications → MAPLE Workspace** opens the user-facing application's controls. It has a separate purpose.

## Create, select and return

1. Start the [unified lab](studio-ecosystem.md#start-a-private-exercise) and sign in at the author URL. Select **Project · northstar** under the logo.
2. Expand **Create project**. Keep an existing organization or enter a new organization name to create it with its first project. Enter a project name such as Finance. Names start with a letter and allow up to 40 ASCII letters, numbers, underscores or hyphens.
3. Choose **Create project**. Inspect the new project's Development, Staging and Production environments. The selection inside the dialog previews your destination. The sidebar stays on your current project.
4. Save your work, choose **Switch project** and sign in with the same role's key from the private terminal. The fresh document clears unsaved edits, pending browser requests and views. Work already admitted on the server can finish. Keys stay out of local storage and URLs. The server remembers the last authorized selection per role. Other open tabs keep their own scope.
5. Open **Build → Agent Harness** and save a definition. Change environments, confirm the definition is absent, then return to see it again. All three environment names in the disposable lab use isolated synthetic data. Choosing Production there cannot deploy anything.

![Create a Studio project](qa/studio-project-create.png)

## Manage a project

| Control | Behavior |
| --- | --- |
| Manage project | Grant or remove access for the local reviewer across this project's configured environments. The operator holding the author key manages all projects in this catalog. These two roles are distinct from directory users and MFA administration. |
| Clone project | Copy local templates and limits into the same organization. The clone starts without grants, secret aliases, shared references, operational data or real database bindings. |
| Archive and restore | Switch away before archiving. Archive blocks project access and suspends outgoing template shares. Restore makes existing permissions and links effective again. The initial project remains available for recovery. |
| Work budget | Set 1–128 shared lab units per environment or pause new metered work. The Agents, Playground, Harness and Graph Designer screens see the same meter. Existing work and active processes are preserved. |
| Secret aliases | Record up to 16 reference names per environment. Keep values in your existing secret manager. An alias does not provision a credential or change a connector. |
| Templates and sharing | Save up to 16 single-line, non-sensitive templates per environment, each up to 512 UTF-8 bytes. Share a read-only reference with another project environment in the same organization. Revoke it at the source. Already viewed text can be retained by its recipients. |
| Recent activity | The author can inspect the last 128 catalog changes, including decisions on reviewer access and sharing. This bounded history is separate from application and workflow audit logs. |

The directory supports 32 projects and 256 shares. A disposable process can open six environments, including the original, subject to local PostgreSQL capacity. Each provisioned environment has its own private PostgreSQL instance and temporary files. Closing Studio tabs does not reclaim those instances. End the launcher to discard the lab. A lost response requires a refresh before retry. Check whether the change already took effect. Following a stale write, review retained draft fields against current data.

![Staging budget and project selection](qa/studio-project-staging.png)

## Persistent local management

Use a dedicated, private POSIX directory with mode 0700 and one launcher process. This mode persists settings and connects to existing local PostgreSQL data for reading. The legacy single-project server, managed identity listeners and fleet listeners keep their configured boundaries. They display the project label without a switcher.

Set the existing [Studio operator, reporting and runtime connection variables](management-studio.md) and supply MAPLE_REVIEW_USER with optional MAPLE_REVIEW_PASSWORD for an independent local reviewer login. All four database usernames must differ. Provide absolute MAPLE_PG_SOCKET and MAPLE_RUNTIME_SOCKET paths and leave host variables unset. Use an existing local secret manager. The server uses the operator and reviewer privilege checks and forces read-only database transactions. No schema changes or new PostgreSQL grants are performed.

For each binding supply organization, project, environment, policy database and workflow database in that order. The database names in each binding override the corresponding environment defaults. The first binding must be the original project's development environment. Use distinct databases dedicated to those scopes. Example for an operator who already has the corresponding databases and roles:

```sh
python -m tools.studio_projects --catalog "$HOME/.maple-studio-projects" \
  --bind northstar procurement development procurement_policy procurement_runs \
  --bind northstar finance staging finance_policy finance_runs
```

Keep both loopback URLs and session keys private. Press Enter in the terminal to invalidate the keys and release the catalog lock. Restart with the same catalog path and bindings to resume. Local metadata includes names, templates, alias names, access decisions and the last selection. Back up the entire stopped catalog in private storage. Restore only with matching bindings.

New projects start without reviewer access. Grant it explicitly as author. Adding a new binding clears the project's earlier reviewer grant. Every launch validates the full mapping before saving any new binding. Missing bindings remain unavailable. Each stored fingerprint identifies a canonical socket path and database name. Never replace the underlying database at a pinned endpoint with unrelated data. Use a new, separately reviewed catalog for a replacement installation. A project created in Studio stays disconnected until an operator supplies its binding and restarts the launcher.

The local listener permits catalog administration and business-data reads only. Active quotas and offline execution belong to the disposable lab. There is no automatic cloud provisioning, production deployment, directory synchronization or credential vault in this launcher.

## Request boundary

The authenticated browser loads the [catalog contract](plans/studio-projects.md) and pins the environment ID in the X-Maple-Project header. An ID confers no authority. Each request checks the role and binding under the same lock as revocation. Independent PostgreSQL sources keep tenant-wide policy queries separated. Existing MAPLE APIs and database columns retain the workspace identifier. See [verification](qa/studio-projects.md).
