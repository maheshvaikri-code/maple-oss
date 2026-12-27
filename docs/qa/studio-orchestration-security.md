# Phase 20 G5 security and privacy review

**Pass for the private synthetic checkout exercise at 4f84988.** Reviewed dbadecc..4f84988 against the [brief](../briefs/studio-orchestration.md) and [plan](../plans/studio-orchestration.md). No blocking findings within that scope. This verdict excludes the separate physical host harness, site authorization and production use.

## Security Reviewer

The assets are scheduling authority, tenant assignments and local ledger integrity. Entry points are the operator's JSON, path and drain list, stored snapshot and worker reply. A stale controller could duplicate work or overwrite newer outcomes. A misconfigured executor could route work to the wrong machine.

- The controller caps input at 65,536 bytes, checks nesting and duplicate keys, and validates strict job and pool schemas before dispatch. Placement checks tenant and skill, quotas, drain and quarantine. Logical host names never become shell arguments or network destinations.
- SQLite uses bound values and fixed statements. The ledger checks owner, modes, file identity and single links, including mode and link checks for existing sidecars. Transactions take the write lock before checking time and enforcing owner, epoch and revision on writes. Snapshots have a 256 KiB limit and canonical JSON validation.
- The fixed Python command uses an argument array, isolated mode, empty environment and three-second timeout. A single valid request produces at most seven reply bytes. The controller checks exact output, exit status and stderr. The child shares the operator's OS identity. Keep the interpreter, checkout and all directory ancestors under trusted control. Path checks cannot protect against concurrent replacement by a privileged writer.
- **Initial operational limit at effc928, addressed below.** The controller reserves an entire wave before submitting it to a 16-thread pool. Lease loss fences commits. Already submitted work, including tasks waiting for a thread, can execute after takeover. Restrict tasks to disposable arithmetic. The separate site harness must enforce its own host binding, channel authentication, deadlines and physical concurrency caps across controllers.

## Privacy review

The private local ledger retains synthetic policy, tenant, host and job labels, arithmetic values, attempts, assignments, quarantine and outcomes plus a random controller ID, timing and revision metadata. The operator retains the ledger and input after shutdown. No automatic deletion is provided. The durable fixture also stores synthetic workflow input and aggregate results in its disposable database. Local children receive only skill and value over stdin. CLI reports contain counts and revision, with generic scheduling errors. No new vendor, network endpoint, personal data requirement, dependency or license change appeared. Keep real identifiers and payloads out of this exercise.

## Local evidence

Ran `python -B -m pytest -q -p no:cacheprovider -o addopts= tests/test_studio_{leases,placement,slot,orchestration}.py` with the existing pytest-asyncio fixture scope warning. Ran `python -B tools/check_secrets.py --base $(git rev-parse dbadecc)`, applied the same matcher to tracked and nonignored untracked regular working files excluding symlinks, and ran `python -B -m pip check`.

~~~text
91 passed in 0.51s
Secret scan clean across 6 commit(s).
working files 2531 matches 0
No broken requirements found.
~~~

Ran `pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` with socket connections disabled and a requests adapter using locally cached PyPI responses. The initial adapter omitted session headers and failed to read the cache. Preparing requests with session headers retrieved all 24 records. Advisory coverage ends at the cache date. Refresh before release and track artifact hashes separately for the unchanged lock.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~

## G5 recheck at 4f84988

**Pass within the same synthetic scope.** Reviewed effc928..4f84988. Each worker thread now checks owner, epoch, expiry and revision under the ledger write lock before it calls the executor. The 17-job regression exercises a takeover with 16 occupied threads and verifies that the queued job never reaches the old executor. A thread that already passed authorization can still proceed after leadership changes. Admission and physical execution remain separate.

Standby checks the batch and reads a fresh revision on each busy retry, waits at most 65 times and returns counts when no reservation remains active. It requires an existing reservation for takeover. Repeat drains on each invocation. Status rejects unrelated nonempty SQLite files with no tables. The snapshot read now binds its limit as a SQL parameter. No change to dependency inputs or privacy flows.

Repeated both scans and the focused pytest command above. The same fixture warning appeared.

~~~text
Secret scan clean across 8 commit(s).
working files 2534 matches 0
95 passed in 0.67s
~~~

Ran `bandit tools/{_studio_{leases,placement,slot},studio_orchestration}.py`. Both low findings concern the intentional subprocess in tools/_studio_slot.py. B404 at line 6 flags its import. B603 at line 65 flags the invocation. Neither identifies a path for task input to become executable code. The interpreter is trusted, flags and script are fixed, no shell runs, and validated task data passes through stdin. Both are nonblocking in this scope. No suppression was added.

~~~text
	Total issues (by severity):
		Undefined: 0
		Low: 2
		Medium: 0
		High: 0
~~~
