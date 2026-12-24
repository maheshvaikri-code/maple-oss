# G5 independent QA · Site qualification

2026-12-23 · QA Engineer · Candidate `c5cd72e86da3971c207634e159fee108ee38d996`
against `a612516`. Excluded the unrelated README edit.

**Local verification passed.** No blockers reproduced. The release owner
tracks installed kit verification and full regression separately. Security
review is independent.

## Evidence by criterion

| Scope | Executed check | Observation |
| --- | --- | --- |
| S1 | Workflow and handoff subprocess tests | Replayed and verified both IDs after local promotion with one run and task. Incomplete ledger, absent work, wrong login, marker, task and bad result were rejected. The verification test observed zero submit calls. |
| S2 | Archive and audit tests plus the verbatim Python example in the archive guide | Readback, retention and holds behaved as specified. Corruption, unsafe paths, competing publication, interrupted writes and failed directory sync exercised the recovery paths. |
| S3 | Simulated Linux and Darwin collection and CLI checks with synthetic reports and pinned bytes | Stale, duplicate, incompatible and mixed reports failed. The test accepted 900 seconds and rejected 901 seconds. Size probes below confirmed inclusive limits. |
| S4 | Local database rehearsal with identity, reconciliation and handoff tests | Both runs passed with no skips. Physical sites, network, storage and the soak remain unqualified. |

Darwin arm64, Python 3.12.16, PostgreSQL 17.12 with private Unix sockets
and NATS on loopback. Each run used a fresh temporary PostgreSQL cluster
with `MAPLE_TEST_POSTGRES=1` and `MAPLE_TEST_HARNESS_DRILL=1`.

```sh
python -m pytest tests/durable/test_site_workflow.py tests/durable/test_site_handoff.py tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_audit.py tests/durable/test_reconcile.py tests/durable/test_identity_drill.py -q -o addopts= -rs --tb=short
```

Summary lines from the two runs

```text
66 passed in 7.91s
66 passed in 6.92s
```

Both runs emitted a pytest-asyncio deprecation warning for unset
`asyncio_default_fixture_loop_scope`. The Mac PostgreSQL bin directory
lacked `pg_basebackup` and `psql`. Linux tool availability was simulated.

## Independent boundary probes

For each row the offline checker received three distinct synthetic reports.
Columns give wheel bytes, report bytes, exercise length and process exit code.

```text
67108863 1024 32 0
1024 4095 32 0
1024 1024 31 1
67108864 1024 32 0
1024 4096 32 0
1024 1024 32 0
67108865 1024 32 1
1024 4097 32 1
1024 1024 33 1
```

With an intentionally wrong database login, valid arguments reached the
login check. Invalid lengths failed before connection setup.

```text
client 62 1 {"error": "WRONG_LOGIN"}
client 63 1 {"error": "WRONG_LOGIN"}
client 64 2 {"error": "INVALID_ARGUMENTS"}
marker 63 1 {"error": "WRONG_LOGIN"}
marker 64 1 {"error": "WRONG_LOGIN"}
marker 65 2 {"error": "INVALID_ARGUMENTS"}
exercise 31 2 {"error": "INVALID_ARGUMENTS"}
exercise 32 1 {"error": "WRONG_LOGIN"}
exercise 33 2 {"error": "INVALID_ARGUMENTS"}
```

## Final candidate sign-off

**QA passed for local scope at `c73aa5613d1558ecf3c419948fb9aca48553b815`.**
The expanded run included the Harness crash drill, rejection of an
unprotected temporary directory, the workflow annotation change and
simulated unsupported platforms for archive and preflight. No skips.
The same pytest-asyncio warning remains.

```sh
python -m pytest tests/harness/test_drill.py tests/durable/test_site_workflow.py tests/durable/test_site_handoff.py tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_audit.py tests/durable/test_reconcile.py tests/durable/test_identity_drill.py -q -o addopts= -rs --tb=short
```

```text
77 passed in 10.36s
```

I also ran `run_drill()` with temporary parents resolving to 55, 56 and
57 bytes. Both accepted paths completed the PostgreSQL drill. The rejected
parent remained empty.

```text
55 completed
56 completed
57 DRILL_TEMP_PATH_TOO_LONG
```
