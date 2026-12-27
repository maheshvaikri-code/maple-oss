# Phase 24 independent G5 QA

**Focused local verdict — pass** for `49f76d4..aea08b3` on macOS, Python 3.12.16, PostgreSQL 17.12. One local host, disposable clusters, synthetic jobs and simulated approvals. No local defect reproduced. Security review and final release qualification are separate.

| Brief | Evidence and scope |
|---|---|
| 1 | Witness tests rejected malformed IDs, links, contention and replay. Every callback was interrupted by false return and exception. Abrupt process exit during promotion consumed the claim. Missing fence and replaced gateway archive stopped the drill. |
| 2 | Real PostgreSQL tests rejected wrong role, cluster, timeline, future WAL position, paused replay, mutations in each of five tables and changed sequence state after promotion. Both handoffs required post-promotion readback. |
| 3 | Independent gateway processes transferred one unsettled reservation. Tests observed stale settlement rejection during the new live lease, exactly one second attempt, generation 2 and clean release. The rebuilt pool returned all 12 complete at epoch 3. |
| 4 | Local simulation passed. No physical Linux lab, remote approval, geographic failover or production readiness verified here. |
| 5 | README, diagrams, runbook and rollback evidence remain outside this candidate diff. Recheck those artifacts and full regression on the final candidate. |

## Execution

With the supplied isolated Python and PostgreSQL binaries first on PATH, `PYTHONPATH=$PWD` and `MAPLE_TEST_POSTGRES=1`, I ran the following commands. The pytest excerpt omits coverage output and a pytest-asyncio fixture-scope deprecation warning.

```text
$ python -m pytest -q tests/test_studio_handoff.py tests/durable/test_{regional_gateway,studio_region,studio_multisite_drill}.py
collected 34 items

tests/test_studio_handoff.py ..........................                  [ 76%]
tests/durable/test_regional_gateway.py ..                                [ 82%]
tests/durable/test_studio_region.py ...                                  [ 91%]
tests/durable/test_studio_multisite_drill.py ...                         [100%]
============================= 34 passed in 29.67s ==============================
$ python -m tools.studio_multisite_drill
{"handoffs": [["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"], ["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"]], "rebuilt": {"done": 12, "epoch": 3, "generation": 2}, "recovery": {"done": 12, "epoch": 2, "retried": 1}, "timelines": [1, 2, 3]}
```

For an additional witness check I patched `os.fsync` to raise an I/O error after the synthetic promote callback returned true. I called the handoff twice with the same ID and private temporary directory. The callback log across both attempts ended at the first promotion. No reopening occurred.

```text
1 Witness unavailable or approval already used
2 Witness unavailable or approval already used
['prepare', 'before', 'fence', 'fenced', 'promote']
```
