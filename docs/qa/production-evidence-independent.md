# Independent G5 verification of production recovery evidence

**QA verdict – pass for the focused local suite.** Security review is separate.
Base `2efcdb0c8127c786895f6ff368be69b3043a5ffd`. Tested Git blobs
`be4e2a18` (inventory), `e8357031` (production evidence tests) and
`c926f128` (recovery test).

The test harness created private PostgreSQL clusters and enabled restore tests.
The following command exited with status 0.

```sh
PATH=/tmp/maple48/labenv/bin:/tmp/maple48/pg/bin:$PATH PYTHONPATH=$PWD:$PWD/apps/maple-bot/src:/tmp/maple48/deps TMPDIR=/private/tmp MAPLE_GRAPH_RESTORE=1 python /tmp/maple-production-qa/run.py tests/test_production_evidence.py tests/test_production_recovery.py tests/durable/test_evidence.py
```

```text
..............................                                           [100%]
30 passed in 7.60s
```

Pytest also warned that `asyncio_default_fixture_loop_scope` is unset.

| Plan criterion | Executed check and result |
| --- | --- |
| Release and audit drift | Changing the actor affected events alone. Changing the release revision affected definitions alone. Pausing affected both. |
| Enrollment isolation and permissions | Enrolling one workspace preserved the other workspace's original bytes. Capture denied the sender. |
| Unavailable or changed admission | A disabled trigger or missing history table raised INVALID_ADMISSION. Changing the admission function configuration changed definitions. |
| Restore parity | The restored copy matched the source pin before replay. Paused admission held, duplicate submissions returned the original IDs and each expected receipt was present after draining. |
| Existing contract | The durable evidence suite exercised capture, comparison, rejection and command handling. |

The inventory uses the existing read-only repeatable-read transaction for all categories. A second transaction committed a proposal after the definitions read. The in-progress capture stayed byte-identical to the original. The next comparison detected changes in both definitions and events. Older pins for enrolled workspaces require renewal from the trusted source. This run covers local recovery only.
