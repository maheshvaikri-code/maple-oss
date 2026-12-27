# Studio Control Center security and privacy review

**G5 security and privacy pass** for the private synthetic lab. Reviewed `e4f90a9..8269020` against the [brief](../briefs/studio-control.md), [implementation contract](../plans/studio-control.md), [verification plan](../plans/studio-control-verification.md) and [ADR 236](../adr/236-studio-control.md).

## Security Reviewer

**Resolved · persisted journal input.** Plan B treats file contents as untrusted. At `d285c86`, `Store.read` and `_update` materialize incidents without a count limit. Event and notification strings, pending fields and reminder deadlines lack equivalent validation to that used for observations. An inconsistent file could return arbitrary text in a JSON download or distort pause decisions. At `e69fbaf`, the transaction validates bounded control rows, warning prerequisites, member and decision IDs, mute and pending deadlines before use. History projection validates roster, timestamps, code formats, statuses and notification IDs. Malformed rows fail closed. No outstanding blocker for this scope.

An independent temporary journal probe set a pending expiry equal to the stored clock at 10 ms and attempted approval at that same time. Before the final clock guard the probe printed `expired row allowed`. At `e69fbaf` I repeated it and reran all three focused test files.

~~~text
expired row blocked
48 passed in 1.17s
~~~

The assets are workspace metrics, incident history and the authority to pause reminders. The loopback endpoint checks Host, Origin, bearer and directory authority. It parses a size- and depth-limited JSON object and rejects additional command fields. The server selects the cluster, role and member. Decisions recheck authorization after sampling. SQLite serializes decisions and requires a different member and a current request ID. Changes to warning episodes cancel pending requests. Critical transitions bypass suppression. Directory revocation and journal writes use separate stores, so a request already authorized can finish.

SQL values use parameters. The view appends text nodes and exports a local JSON Blob under a fixed filename. Errors return generic responses. No new shell execution, executable deserialization, external notification destination, dependency or license change appeared.

The owner must control the entire stable path, system clock, reporting source assignments and directory lifecycle. The journal checks the direct parent, file and sidecars, schema, tenant, workspace, roster and a binding to directory type, resolved path and rules. A directory replacement at the same path needs a new journal. File checks cannot authenticate a deliberate rewrite by the operating system account. The persisted clock prevents a previously observed expiry from reversing. A backward clock step can delay future expiry.

## Privacy review

Use synthetic identifiers only. The journal stores scope, aggregate minute observations, active incidents, pause state, transitions and notification IDs. Pending requests include the opaque author member ID for separation of duties. The member ID stays out of reports and downloads. Observations retain 1,440 minute buckets per cluster. History and notifications retain 200 rows each. Active incidents can persist until resolution. Expired requests are cleaned up on journal activity. Browser downloads, prior journals, backups and SQLite free pages have separate lifetimes. No secure erasure claim or real personal data processing was tested. Any real deployment would need a data inventory and a verified retention and deletion policy across copies.

## Final verification

At `8269020` the SQLite length cap uses a Python version guard and the history list carries a type annotation. I checked the effective limit inside a temporary journal transaction with `db.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)`, repeated the frozen-clock probe and reran the three focused test files. The cap applies on Python 3.11 and later. Earlier versions rely on application checks and SQLite defaults. I did not exercise older interpreters in this review.

~~~text
3.12.16 SQLITE_LIMIT_LENGTH 16384
expired row blocked
48 passed in 1.22s
~~~

## Local evidence

At `d285c86` I ran `python -m pytest -q -p no:cacheprovider -o addopts= tests/test_studio_control.py tests/test_studio_control_store.py tests/test_studio_control_metrics.py`. Pytest also reported the existing pytest-asyncio fixture loop scope deprecation warning. An independent loopback probe downgraded the author's directory role inside the sampling callback and checked for an absent request.

~~~text
33 passed in 1.45s
downgrade during sampling 400 pending None
~~~

Ran `python tools/check_secrets.py --base $(git rev-parse e4f90a9)`, the same credential patterns over tracked and nonignored untracked regular working files excluding symlinks, and `python -m pip check`.

~~~text
Secret scan clean across 9 commit(s).
working files 2484 matches 0
No broken requirements found.
~~~

Ran pip-audit with `-r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` through an in-memory requests adapter reading only local cached PyPI responses with socket connections disabled. All 24 pins had records from December 25. Refresh advisories before release. The existing lock lacks artifact hashes.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~
