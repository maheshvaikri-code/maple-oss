# Independent lifecycle verification · Phase 22

[ROLE: QA Engineer] · 2026-12-27 · Class L · G5 local scope

**PASS for the focused local checks at 1ef30ec.** No additional defect reproduced. Full regression, independent security review, browser keyboard and failure states, physical takeover, site capacity, recovery measurements and withdrawal require separate evidence before overall sign-off.

## Acceptance and adversarial checks

| Brief | Executed | Observed |
|---|---|---|
| AC1 | Real resident loss, agent loss, capped provisioning, same-host contention, repeated batches, changed payload, empty, 256 and 257 jobs, history saturation | Focused tests passed. CLI duplicate left queue depth at two. One interpreter start for both jobs. |
| AC2 | Concurrent acquisition, expired and stale settlements, clock rollback, quota, drained release and late renewal | One winner, no stale settlement. The added three-host regression passed on the updated candidate. |
| AC3 | Revocation under load, old token reuse, wrong binding, changed roster, credential files, four concurrent staging calls | Fencing tests passed. Exactly one stage committed. |
| AC4 | Wrong role, self-approval, stale and expired vote, pause and deferral replay, retained history and managed control routes | Tests passed, including newest 20 public events and all 22 private actors. |
| AC5 | Local worker cleanup and stop after drain | Zero active residents and no live lease after CLI exit. No throughput or physical readiness inference. |

## Evidence

Ran `bash /tmp/maple22qa/target` with Python 3.12 and a fresh private PostgreSQL socket per invocation. The script runs pytest with `-q -o addopts= --tb=short` on tests/durable/test_studio_lifecycle.py, tests/durable/test_lifecycle_runtime.py, tests/test_studio_residents.py and tests/test_studio_control.py. The candidate advanced from f312be5 during review. Reran after the retry rotation change and additional regression test. Both runs emitted the pytest-asyncio unset default fixture scope deprecation warning.

```text
26 passed in 7.15s
27 passed in 6.85s
```

Independent fresh database probe used `python -m tools.studio_lifecycle --tenant a --workspace lab` to install one local square host, submit identical single-job payloads under one, two and two again, serve for two seconds and inspect status. Then called Life.acquire with the same owner for six TTLs, raced four unique Life.stage calls and raced four identical submissions of a third batch. The first harness invocation lacked database configuration and raised INVALID_DATABASE_CONFIG. Reinitialized the private test environment before the following run.

```text
{"active": 0, "restarts": 0, "starts": 1}
{"done": 2, "epoch": 1, "events": [], "failed": 0, "generation": 1, "live": false, "paused": false, "pending": null, "queued": 0, "revoked": false, "running": 0, "staged": false, "version": 0}
-1 rejected
0 rejected
1 2
59 2
60 2
61 rejected
staged 1
{'version': 1, 'paused': False, 'revoked': False, 'staged': True, 'pending': None, 'generation': 1, 'epoch': 2, 'live': True, 'events': [{'version': 1, 'action': 'stage', 'at': 1798402918333}], 'queued': 1, 'running': 0, 'done': 2, 'failed': 0}
```
