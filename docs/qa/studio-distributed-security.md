# G5 security and privacy review of distributed Studio

**G5 security and privacy pass at c7fb33f for the private synthetic lab.** Reviewed the changes since 0e81e54 against the [brief](../briefs/studio-distributed.md), [packages](../plans/studio-distributed.md), [verification plan](../plans/studio-distributed-verification.md) and [ADR 237](../adr/237-studio-distributed.md). Scope is a private synthetic lab only.

## Security Reviewer

**Resolved blocker · Reporting authority.** At 24e2c5e, tools/studio_fleet.py uses Database.from_env() for the policy reader. This takes MAPLE_PG_USER, which holds the operator identity in a Studio shell, ignoring MAPLE_REPORT_USER. Neither collector source enforces effective read-only privileges. Using only SELECT statements leaves the process holding excessive authority. The [G4 owner-login probe](../reviews/studio-distributed.md) independently demonstrates both elevated readers succeeding. Require dedicated reporting access and reject elevated logins on each source. Repeat the reporting fixture with separate elevated credentials and genuine reporting logins. G4 also identifies a queue lock timing issue affecting the reliability of the clock used to decide expiry.

**Transport and injection.** The assets are workspace aggregates, journal integrity and authority to retry deliveries. A reporting host can misrepresent its own readings. Require authenticated operator-controlled pipes, one writer per cluster, trustworthy time and protected local directories. The 4,096-byte frame decoder checks depth, duplicates, shape, source states, route and freshness. The journal serializes strict timestamp checks. SQL values are bound. UI labels use text nodes. No new dynamic code execution, shell interpolation, arbitrary command endpoint or public listener appeared.

**Delivery and decisions.** The receiver restricts HTTPS to numeric loopback with an explicit CA, certificate validation, fixed routes, socket timeouts, response deadline and no redirect handling. An ambiguous send needs receiver deduplication by stable ID. The queue binds roster scope, port, CA and format. Requests use server-side membership and local cluster selection. The handler rechecks managed authority before deciding. The queue requires distinct members and single-use request IDs. One approval permits up to three attempts. Directory changes and queue writes remain separate transactions. A request already authorized may finish.

**Custody.** Recovery checks an independent SHA256 witness before opening the copied database, validates scope, integrity and history, clears journal proposals and pauses, and publishes by exclusive hard link. The operator must protect ancestor directories, the witness and directory identity at its resolved path. A malicious owner can rewrite local files. The separate queue is outside the snapshot. At c7fb33f the queue binding includes the resolved journal path, device and inode. The recovery test rejects the old queue with a pending request on a fresh journal path. Stop old processes, choose fresh paths for both stores and reconcile IDs with the receiver before restarting delivery. Filesystem IDs may be reused and the binding is calculated when attaching the queue.

**Recheck at c7fb33f.** The collector now requires MAPLE_REPORT_USER and uses separate runtime settings. Reader checks the session identity, elevated role flags, membership, schema and database creation rights, application function execution and table and column mutation privileges before yielding a read-only transaction. This also runs on subsequent connections after a source outage. The disposable PostgreSQL test rejects owners on both sources, the author and runner, and missing reporting credentials even when an operator login is available. Dedicated reporting still works. The checks cover the configured application schema. Operators remain responsible for grants outside that schema. Live queue callers now supply a clock function evaluated under the SQLite write lock. No outstanding security blocker in this scope.

## Privacy review

The stream carries synthetic tenant, workspace and cluster labels, time, source states, runtime counts and optional aggregate usage. The webhook receives ID, cluster, code, status and timestamp. Chat receives ID and a text rendering of cluster, code and status. No agent content, endpoints, credentials or member IDs are required by either receiver. Command reports omit member IDs. Pending requests retain the opaque author and expire after five minutes on activity. The queue retains up to 1,000 outstanding jobs, a 200-entry checkpoint and 200 decisions including opaque member IDs. Quarantined jobs can remain indefinitely. Journal points retain up to 1,440 minute buckets per cluster. Copies, local receiver logs, SQLite free pages and backups have separate lifetimes. No new dependency, license or third-party processing was introduced. Real data processing, deletion guarantees and external delivery remain outside this review.

## Local evidence

At 24e2c5e, ran python -m pytest -q -p no:cacheprovider -o addopts= on tests/test_studio_{dispatch,stream,recovery}.py and tests/test_studio_fleet.py::test_private_receivers. Pytest emitted its existing asyncio fixture scope deprecation warning. Ran python tools/check_secrets.py --base $(git rev-parse 0e81e54), the same pattern over tracked and nonignored untracked regular working files excluding symlinks, and python -m pip check.

~~~text
72 passed in 0.45s
Secret scan clean across 7 commit(s).
working files 2507 matches 0
No broken requirements found.
~~~

Ran pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off with socket connections disabled and an in-memory requests adapter reading local cached PyPI records only. Refresh advisories before any release. The existing lock has no artifact hashes.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~


## Recheck evidence

At c7fb33f ran `python -m pytest -q -p no:cacheprovider -o addopts= tests/test_studio_{dispatch,fleet,stream,recovery}.py` including the disposable PostgreSQL fixture, loopback TLS, queue lock and restore isolation tests. The existing asyncio configuration warning remained. Repeated both secret scans. No dependency files changed since the offline audit.

~~~text
75 passed in 5.02s
Secret scan clean across 9 commit(s).
working files 2511 matches 0
~~~
