# G4 review of distributed Studio operations

Code Reviewer · 27 December 2026 · `0e81e54..c7fb33f` · **Pass after recheck**

Reviewed against the [brief](../briefs/studio-distributed.md), [packages](../plans/studio-distributed.md), [verification plan](../plans/studio-distributed-verification.md) and [ADR 237](../adr/237-studio-distributed.md).

## Findings

| Severity | Location | Impact and required change | Status |
| --- | --- | --- | --- |
| BLOCKER | tools/studio_fleet.py, _collect | The collector read both sources under owner logins. Check effective reporting privileges on each source before reading. Test each elevated login separately and keep genuine reporting accounts working. | Fixed by c7fb33f |
| MAJOR | tools/_studio_dispatch.py, lines 161–186 and callers in studio_fleet.py and _studio_control.py | Queue timestamps are sampled before SQLite grants the write lock. A concurrent dashboard read can advance the clock, reject a legitimate dispatcher tick and terminate delivery. Read the live clock inside the lock for all queue operations. Keep rejection of real clock reversals and test contending callers. | Fixed by 15954dd |

## Initial evidence at 24e2c5e

`python -m pytest -q tests/test_studio_{stream,dispatch,recovery,fleet}.py` produced these excerpts.

~~~text
tests/test_studio_stream.py ...................................          [ 47%]
tests/test_studio_dispatch.py ...................                        [ 73%]
tests/test_studio_recovery.py .................                          [ 97%]
tests/test_studio_fleet.py ..                                            [100%]
============================== 73 passed in 6.31s ==============================
~~~

The disposable reporting fixture from tests/studio_lab.py supplied owner.user in both MAPLE_PG_USER and MAPLE_RUNTIME_USER. Running `python -m tools.studio_fleet collect --tenant northstar --workspace procurement --cluster east --limit 1` returned the following exit code, stdout and stderr.

~~~text
0 b'{"tenant":"northstar","workspace":"procurement","cluster":"east","at":1798388890338,"sources":[{"name":"runtime","status":"ok"},{"name":"policy","status":"ok"},{"name":"observe","status":"disabled"}],"runtime":{"queued":3,"active":4,"needs_reconciliation":0},"nodes":{},"observe":null}\n' b''
~~~

A temporary private queue had one thread performing `q.ingest([], _now())` followed by `q.deliver(print, _now())` and three threads performing `q.report("east", _now())`. Over 100 iterations per thread, counting ValueError messages produced this result.

~~~text
[('dispatch', Counter({'Invalid or stale queue clock': 1})), ('report', Counter({'Invalid or stale queue clock': 3})), ('report', Counter({'Invalid or stale queue clock': 4})), ('report', Counter({'Invalid or stale queue clock': 5}))]
~~~

## Scope

Reviewed frame projection and replay, scoped delivery, retry fencing, managed command routing, browser controls, witnessed publication and revocation of journal decisions. The independent queue lives outside the recovery snapshot. Recovery instructions must cover reconciliation of any surviving queue before reuse. The site report distinguishes the live transport exercise from offline decoder replay. Browser execution and full regression belong to G5. Operator guidance and changelog were outside this revision.

## Recheck at c7fb33f

Both findings are closed for the private synthetic scope. The collector now requires a separate MAPLE_REPORT_USER. It uses a read-only transaction and checks the login and effective permissions before aggregate reads on each reporting connection. The original disposable owner probe with MAPLE_REPORT_USER and MAPLE_RUNTIME_USER set to the owner produced the following result.

~~~text
1 b'' b'Fleet collect stopped. Check scope, source, clock, storage and delivery continuity.\n'
~~~

The live UI and dispatcher now pass the clock callable to SQLite queue operations. Sampling follows the write lock, preserving the rejection of genuine clock reversals. The same four-thread probe with 100 iterations per thread and the updated callable interface produced this result.

~~~text
[('dispatch', Counter()), ('report', Counter()), ('report', Counter()), ('report', Counter())]
~~~

The receiver also binds the queue to the journal path, device and inode. The restored-journal test rejects the surviving queue and starts a fresh one. Use a new path and reconcile deliveries by identifier.

`python -m pytest --no-cov -q tests/test_studio_{stream,dispatch,recovery,fleet}.py` produced this excerpt.

~~~text
collected 75 items

tests/test_studio_stream.py ...................................          [ 46%]
tests/test_studio_dispatch.py ....................                       [ 73%]
tests/test_studio_recovery.py .................                          [ 96%]
tests/test_studio_fleet.py ...                                           [100%]

============================== 75 passed in 5.10s ==============================
~~~
