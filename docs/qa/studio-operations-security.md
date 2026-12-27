# Studio operations security and privacy review

**G5 pass for local synthetic use only.** Reviewed `aa8416c..298bdb4` against the [brief](../briefs/studio-operations.md), [contracts](../plans/studio-operations.md), [verification plan](../plans/studio-operations-verification.md) and [ADR 235](../adr/235-studio-operations.md). No blocking findings in that scope. This review excludes remote qualification and real identity data.

## Security Reviewer

The protected assets are workspace activity, producer metadata and operator credentials. An unauthorized request or a misassigned ledger could expose another workspace's activity.

* The loopback POST route checks host, origin and bearer authorization, rechecks identity after reading the bounded body, accepts only an empty object and excludes directory administrators. Reads do not extend idle time. Studio also checks the configured operator role before sampling. Revocation applies to subsequent requests. An already authorized read can finish.
* Runtime counts use a read-only transaction with bound workspace values. Existing policy reporting covers the tenant. Observe checks private storage, ledger tenant, row identifiers and selected event tenants. A matching workspace argument records the operator's assertion. The event schema cannot verify workspace membership. Use a dedicated ledger and trusted, stable private path per workspace. Occupancy counts every retained row, including rows outside the sampled window.
* Output uses DOM text nodes and no-store responses. Monitoring failures return generic status. No new shell execution, dynamic SQL, executable deserialization, external notifications or workload writes appeared in the change.
* Each source has one outstanding task, at most one immediate retry on recognized transient errors and a cooldown. The three-second wait bounds sampling, while an underlying read can continue. Output is capped at 20 traces with 40 displayed spans each. Projection can still process the full 100,000-row ledger, and policy node counts are checked after retrieval. Size the host for source volumes before wider use.

## Privacy review

Synthetic fixtures supply agent, workflow, node, producer, event, parent and trace identifiers. Operators see these labels, timestamps, outcomes, durations, incident descriptions and aggregate activity, usage and cost for diagnosis. Producers must keep credentials, personal identifiers and prompts out of labels. The projection excludes raw payloads and exception text. No additional durable store, third-party transfer, dependency or license change appeared.

The 15-minute event window limits display. Existing source retention and backups remain independent. The last sample can remain in process memory until replacement or shutdown. Resolved history holds up to 20 entries. An unsuccessful refresh can leave the previous sample visible. No real personal records were authorized or tested. Before introducing any, establish purpose, lawful basis, residency and retention for each copy and verify deletion across sources, caches and backups.

## Follow-up at `298bdb4`

The partial-window flag discloses no additional event contents. Incomplete zero-error samples preserve the existing incident without retaining the removed trace in incident history. Polling with a pending draft uses the existing authenticated Operations request and sends no draft fields. HTTP 403 still clears the session. No change in verdict or dependency scope.

Ran the focused `test_pruning_cannot_resolve_errors` and `test_window_and_forecast` checks and repeated both secret scans. Browser automation was outside this independent rerun.

~~~text
2 passed in 0.05s
~~~

## Local evidence

Ran `python -m pytest -q -p no:cacheprovider -o addopts=` with `tests/test_studio_telemetry.py tests/test_management_studio.py`, then separately with `tests/test_directory_boundary.py`. Both runs also emitted the pytest-asyncio fixture loop scope deprecation warning.

~~~text
23 passed in 0.29s
7 passed in 2.02s
~~~

Ran `python tools/check_secrets.py --base $(git rev-parse aa8416c)`, applied the same has_secret patterns to tracked and nonignored untracked regular working files excluding symlinks, and ran `python -m pip check`.

~~~text
Secret scan clean across 7 commit(s).
working files 2459 matches 0
No broken requirements found.
~~~

Ran pip-audit with `-r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` using an in-memory requests adapter for cached PyPI records with socket connections disabled. This covers all 24 pins as of the cache date. Refresh advisories before release. The existing lock lacks artifact hashes.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~
