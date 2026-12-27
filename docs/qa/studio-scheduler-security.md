# Phase 21 G5 security and privacy review

**Pass for the trusted synthetic checkout preview only.** Reviewed `eb82941..d4790d0` against the [brief](../briefs/studio-scheduler.md), [plan](../plans/studio-scheduler.md) and [ADR 239](../adr/239-studio-scheduler.md). No blocking findings in that scope. Physical worker authorization, production data, live failover and external release are outside this verdict.

## Security Reviewer

The assets are scheduler authority, task data and worker credentials. A stale controller, replayed vote or misrouted task could cause duplicate execution, unauthorized scheduling or disclosure.

- Studio checks local host, origin, managed session and role. Only the server supplies member and scope. The scheduler requires an exact action and version, a separate reviewer member and a pending request within 120 seconds. Row locking serializes decisions. Expiry consumes a version at the next ledger operation. Reporting returns only counts, revision and control state.
- PostgreSQL statements bind input values. The schema uses a fixed snapshot size constant and revokes public access. A dedicated trusted owner must control provisioning and existing grants. The post-lock clock, lease, epoch and revision checks fence reservations and dispatch. A task already admitted may start after pause or takeover. Only repeatable work qualifies.
- The batch parser bounds size and depth. Placement validates host, skill and value. SSH receives an argument array with fixed executable, isolated Python source and strictly constrained operator configuration. No task field enters the remote command. Strict host key checking, explicit aliases, isolated configuration and disabled forwarding limit authentication to the configured channels. The channel checks exact nonce and result bytes under a deadline.
- **Low operational risk.** Worker files are checked before lazy launch. The checks do not secure directory ancestors or prevent later replacement. Keep the full path trusted and stable. Operators must verify distinct machines and pins because different aliases alone do not establish physical independence.

## Privacy review

The dedicated database and replicas retain synthetic policy, labels, job values, attempts, assignments, quarantine, lease identifiers and timing. The pending author member identifier enforces separation of duties. Decision or observed expiry clears it from current state. WAL, backups and retained drill directories may retain prior versions. No automated purge was demonstrated. Use synthetic accounts and operator-controlled retention only. Worker configuration contains addresses, account names, host keys and a private identity file. Worker task frames carry only nonce, skill and value. No new analytics, vendor, dependency or license change was identified.

## Local evidence

Ran `python -B tools/check_secrets.py --base $(git rev-parse eb82941)`, the same matcher on tracked and nonignored untracked regular files excluding symlinks, `python -B -m pip check` and `python -B -m pytest -q -p no:cacheprovider -o addopts= tests/test_studio_{channel,workers,control}.py`. The existing pytest-asyncio unset fixture scope warning appeared. This review did not run physical SSH, PostgreSQL drills or the full suite.

~~~text
Secret scan clean across 7 commit(s).
working files 2552 matches 0
No broken requirements found.
44 passed in 1.79s
~~~

Ran `bandit tools/{_studio_{workers,pg_scheduler,channel},studio_scheduler,studio_scheduler_drill}.py`. The **medium** B108 at studio_scheduler_drill.py:34 flags /tmp. The drill creates a fresh private directory with tempfile.mkdtemp. The **low** B404 and B603 at _studio_workers.py:8 and :122 concern the intentional SSH subprocess described above. All three are nonblocking within this scope.

~~~text
		Low: 2
		Medium: 1
		High: 0
~~~

Ran `pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` with socket connections disabled and requests served from local pip-audit cache. Advisory coverage ends on the cached date. Refresh before release. The unchanged lock lacks artifact hashes, a separate supply chain limitation.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~

## G5 recheck at 3136005

**Pass for the same synthetic scope.** Reviewed `d4790d0..3136005`. The first lease records embedded, CLI local or a SHA-256 digest of canonical SSH aliases, addresses, users, ports and host key tokens. The row lock protects the binding check before controller reads, acquisition, admission and writes. Studio reporting and managed decisions remain independent of execution mode. Only a digest of the SSH configuration reaches the database. It excludes the client's private key and stays out of Studio reports. Embedded executors remain trusted. Use a fresh private schema for this preview because install does not migrate the earlier ledger.

Read the new PostgreSQL regression for fallback, moved port and changed key. Independently exercised roster canonicalization with mocked file reads and subprocess launch. Repeated the secret scans, focused pytest command and Bandit scan above. The same pytest warning appeared. No dependency input changed.

~~~text
Stable order, changed user/port/address/pin detected, duplicate key rejected
Secret scan clean across 8 commit(s).
working files 2555 matches 0
44 passed in 1.76s
~~~

All three Bandit results were reviewed at the updated locations. No suppression or security exception is required.

| Finding | Location | Disposition |
| --- | --- | --- |
| Medium B108 | tools/studio_scheduler_drill.py:34 | False positive for predictable temporary paths. Only the parent is fixed. mkdtemp atomically creates a private random directory. The synthetic drill deliberately retains it. |
| Low B404 | tools/_studio_workers.py:10 | Intentional standard library import for managed SSH process lifetimes. No action required. |
| Low B603 | tools/_studio_workers.py:137 | Reviewed invocation. Fixed absolute SSH executable, restricted environment, validated argument list and shell-quoted fixed remote script. Tasks travel through stdin. Keep file ancestors and operator configuration trusted as described above. |
