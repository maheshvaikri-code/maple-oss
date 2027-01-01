# Independent G5 QA · production qualification

[ROLE: QA Engineer] · 2027-01-01 · cc7d5cdf..59163a35c6ce129c5ee289b711e19bdd279286df

**Local regression verdict — pass.** The independent scope covers private host integrations and disposable recovery. Live model evidence remains separate. See the [security review](production-qualification-security.md) for the independent security verdict.

## Acceptance checks

| Brief | Executed check | Result |
|---|---|---|
| 1 | Dialog, Web host and task suites | Bot citation, Workspace approval and reopen, Fleet, Network, Harness journal replay, Mailbox and A2A ran. Wrong scope, unauthorized review, conflicting replay and inactive release checks passed. Repeated authorized deliveries recovered original IDs. |
| 2 | Gate, service and recovery suites | Activation rollback, worker loss, restart and cold copy recovery passed. The restored release stayed paused, refused new work and drained existing work. All 64 expected receipts matched. |
| 3 | Agent suite using its own loopback fixture | HTTP 200 succeeded. HTTP 307 failed without a follow-up request. No live model or remote host was contacted. This check cannot establish live model behavior. |
| 4 | Compared the three private host guides with executed integration paths | The guides identify trusted host assumptions and local test entry points. The command below records the local test environment. |

## Regression evidence

The temporary local launcher uses the repository's tests.test_studio_shared cluster fixture and passes its socket, user and database to pytest with addopts cleared. Run as an unprivileged POSIX user. The second run adds -s to expose measured output. Both exited 0 with a pytest-asyncio warning about unset asyncio_default_fixture_loop_scope.

~~~sh
PATH=/tmp/maple48/labenv/bin:/tmp/maple48/pg/bin:$PATH PYTHONPATH=$PWD:$PWD/apps/maple-bot/src:/tmp/maple48/deps TMPDIR=/private/tmp MAPLE_GRAPH_RESTORE=1 python /tmp/maple-production-qa/run.py tests/test_production*.py
~~~

Selected output from the two runs

~~~text
29 passed in 16.29s
clients=6 requests=256 unique=64 before=32 after=32 duplicate_effects=0 admission_s=0.163 restore_reconcile_drain_s=1.248
29 passed in 16.71s
~~~

Admission measures the initial duplicate burst. The second duration includes startup of the restored copy, reconciliation, drain and verification. These timings apply only to this local fixture. The effect counter covers synthetic handler invocations across a clean shutdown and restore.

## Additional boundary probe

Used the test_production_tasks route fixture and a recording substitute for event submission. Padded a valid JSON carrier with trailing spaces and supplied UTF-8 task bodies containing 2047 é characters plus one to three ASCII bytes. Only the four in-range requests reached the recording substitute.

~~~text
65535 ok
65536 ok
65537 Invalid carrier
4095 ok
4096 ok
4097 Invalid task content
calls 4
~~~

No reproducible defect in this scope. The independent run excludes Qwen, site authentication, remote delivery, a 24-hour soak and deployment. It provides no guarantee of exactly-once external effects.
