# Manage registered releases in Studio

Studio can open a private **Settings → Environments** session for one tenant, workspace and release role. Use it for individual changes governed by your site. For multi-workspace approval based on quality and cost evidence, follow the [staged rollout procedure](production-rollout.md). Studio does not enforce campaign policy.

## Set up two independent sessions

1. Have the owner [install the current runtime and grant access](production-runtime.md#2-install-and-grant). Reapply grants after upgrades so each login can execute the new login check. Use one database workspace per tenant.
2. Give two different people separate protected host environments and distinct PostgreSQL logins. Each login must have exactly one runtime grant across all workspaces, either operator or approver. Use unprivileged login roles without memberships, direct table access, schema creation or database administration permissions. The underlying roles have wider runtime powers than the browser. Keep these credentials private to each service.
3. For each process configure the **runtime** connection with `MAPLE_PG_DATABASE`, `MAPLE_PG_USER` and `MAPLE_PG_SOCKET` or the [verified TLS settings](production-runtime.md#2-install-and-grant). Use a private 0600 copy of the reviewed manifest in `$RELEASE`. Enroll an individual Studio account on a private terminal. Store the password and authenticator separately. The example uses `northstar` and `procurement` from the runtime guide.

In the operator's environment, with the dedicated operator login, run

~~~sh
umask 077
python -m tools.management_studio --tenant northstar --workspace procurement \
  --role operator --enroll-local "$RUNROOT/operator.json" --username publisher
python -m tools.management_studio --tenant northstar --workspace procurement \
  --role operator --identity "$RUNROOT/operator.json" --production-manifest "$RELEASE"
~~~

In the independent approver's environment, with the dedicated approver login, run

~~~sh
umask 077
python -m tools.management_studio --tenant northstar --workspace procurement \
  --role approver --enroll-local "$RUNROOT/approver.json" --username checker
python -m tools.management_studio --tenant northstar --workspace procurement \
  --role approver --identity "$RUNROOT/approver.json" --production-manifest "$RELEASE"
~~~

Enroll once. On subsequent starts use just the command with `--identity`. The profile binds the tenant, workspace, database login and role. Keep the two identity files and authentication factors independent. The database enforces distinct logins, while the site must verify distinct people. Use only the printed loopback address on that host. Never proxy or forward it. Directory, control center and lab settings are unavailable to these sessions.

## Decide and verify

- **Operator** checks the version, revision, full fingerprint and worker availability. Choose **Propose release** and confirm. This replaces any prior candidate for this workflow. The active release continues accepting new runs.
- **Approver** refreshes readiness, checks the same fingerprint against independent review evidence and confirms **Approve release** or **Reject release**. Activation requires a live registered worker and a valid proposer grant. Rejection clears the proposal.
- **Operator** can confirm **Pause release** to stop new runs. Existing work can finish. To roll back, propose a previous pinned version and obtain independent approval again.
- Both people should refresh and inspect **Fingerprint and recent changes** after a decision. A stale revision, worker loss or grant change can prevent a write. If confirmation is lost, check the recorded revision and history before deciding again. Retry refreshes the read only. The browser never resends the decision automatically.

The [run counts and alerts](production-health.md) are point-in-time samples of retained runs for each registered version. Check the displayed sample time. Reviewers also see these signals. Ordinary authors see release status and worker availability. Neither receives release controls. Counts and decisions contain no run inputs, outputs, identities of other operators or database credentials.

## Local verification

Run `python -m pytest -o addopts= -q -rs tests/test_production_admin.py tests/test_production_studio.py` as an unprivileged POSIX user with PostgreSQL tools on PATH. From `apps/maple-web`, run `node tests/studio-production.mjs` with the repository Playwright dependencies and Chrome installed. Both use disposable local authorities. No live release changes are required.
