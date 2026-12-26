# Phase 8 privacy review

**G5 disposition — Pass for private, local synthetic qualification only.**
No blocker for the [brief](../briefs/graph-qualification.md) under that boundary.
This review covers source and test assertions at `3bf2589`. The new race and
upgrade rehearsal were not present at that revision. Their execution and the
full suite belong in the QA record. I did not run tests or delete data.

## Data access and retention

- **Designer.** [The CLI](../../maple/designer/__main__.py) prints both bearer links to the terminal and uses a temporary directory by default. Normal exit cleans up that directory. An explicit store persists. [The server](../../maple/designer/server.py) binds to loopback, checks bearer credentials and suppresses request logging. [Studio](../../maple/designer/studio.py) saves complete definitions including policy operands, plus simulation reports. Both roles can read this history. Only editors can save or simulate. Version and run limits cap counts without expiring old records. Keep terminal captures and workspace files private.
- **Durable guards.** [The SQL authority](../../maple/durable/guarded.sql) stores inputs, checkpoints, submitter, worker and reviewer identities, approval references, intent and timestamped events with actor and evidence. Claims supply state to authorized workers. Workspace operators and approvers can inspect checkpoints and event details across runs. Submitters can inspect their own runs while authorized. The 256-event status window limits the response only. Revocation preserves history. Approval and lease expiry leave stored data intact. Use dedicated synthetic logins and opaque evidence references.
- **Observe.** [GuardTrace](../../maple/observe/guardrails.py) projects durable actions, timestamps and trace-scoped event IDs, omitting actors, evidence, requests and checkpoint contents. Evaluation codes, tenant, agent, producer, trace and optional model usage metadata remain linkable. Use opaque identifiers and restrict each tenant ledger to trusted readers. [Ledger.prune](../../maple/observe/ledger.py) requires confirmation to remove older rows and advance the replay floor. It does not schedule expiry or reach exports, snapshots or backups.

## Evidence and release limits

[Designer history tests](../../tests/designer/test_studio.py) check that
`PRIVATE_FIXTURE` is absent from the database file while an auditor can reopen
the saved document. [Server tests](../../tests/designer/test_server.py) check
token leakage on error. [Authority tests](../../tests/durable/test_guard_authority.py)
check denial of direct input reads alongside permitted approver status access.
[Observe replay tests](../../tests/observe/test_guardrails.py) check omission of
a private marker and replay after confirmed pruning.

**Block expansion to personal or production data.** No cross-store expiry
schedule or tested deletion path through retained labs, archives, logs and
backups was established. Before expanding scope, record each purpose, data
owner, permitted readers, residency and retention period. Exercise access,
export and deletion with seeded records, including restore and replay checks.
Route any legal interpretation to a human. This disposition grants no approval
for live dispatch, remote deployment, external release or certification.

## Follow-up at `2890944`

**Pass confirmed for the same private synthetic scope.** I reviewed the final
test changes and the working copy of the [operator guide](../graph-qualification.md).
This closes the source review gap above. Execution remains a separate QA check.

- The [upgrade driver](../../tests/durable/qualify_upgrade.sh) disables TCP and restricts the socket directory to its owner. Trust authentication makes the local OS account the security boundary. The [probe](../../tests/durable/upgrade_probe.py) checks the socket and source paths, saves the legacy receipt in `receipt.json` and copies full guarded status into `guarded.json` for comparison after rollback. That copy includes checkpoint state and event actors. Protect both files, the cluster, logs and extracted source together. Stopping the server leaves this evidence on disk. The guide assigns disposal to the operator.
- The [race test](../../tests/durable/test_guard_processes.py) passes synthetic amounts, execution keys and outcomes through a local process queue. Both contenders share a database login. The guide correctly limits attribution to separate agent registrations and requires an isolated test cluster. Unlike the upgrade driver, this test relies on operator-selected database settings.
- The [browser test](../../tests/designer/browser.mjs) uses synthetic thresholds and exercises auditor access to historical operands. The existing fragment-removal and denied-write checks remain. Neither the browser exercise nor the rollback rehearsal establishes deletion or readiness for real data.
