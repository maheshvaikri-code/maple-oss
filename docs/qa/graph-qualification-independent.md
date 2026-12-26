# Independent G5 QA · Graph qualification

**Focused verdict — pass** on 2890944, including the upgrade probe changes after 6ce9269. Scope follows the [brief](../briefs/graph-qualification.md). Tested locally on macOS with Python 3.12.16, PostgreSQL 17.12 and Node v24.24.0. All PostgreSQL runs used private Unix sockets with TCP disabled. The rehearsal retains disposable labs under /tmp.

| Criterion | Execution and observed result |
| --- | --- |
| 1 · Upgrade and client rollback | The client from 7783d26 queued pending work, recovered the same receipt after two installations and completed it once. The guarded history matched after rollback and the retired plan refused admission. |
| 2 · Independent workers | The pre-approval worker recorded no calls. After approval one worker recorded the synthetic payment and the other returned NOT_READY. Assertions checked the stored receipt and one approval, consumption and completion. The race and single-worker resume passed again independently. |
| 3 · Browser | Headless Chrome passed the 320 px keyboard walk through editing, validation, version comparison, pinned audit and focus restoration. This exercises the checkout. |
| 3–4 · Installation and broader verification | Installed wheel, full PostgreSQL and NATS regression, security and compliance are separate checks owned by the coordinating team. This report covers focused QA only. |

## Execution excerpts

Repeated the upgrade rehearsal and browser walk after the probe update.

```text
$ bash tests/durable/qualify_upgrade.sh
waiting for server to start.... done
server started
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
waiting for server to shut down.... done
server stopped
Private lab retained at /tmp/maple-upgrade.HqxIXUCn
$ node tests/designer/browser.mjs
Designer browser walk passed
```

With MAPLE_TEST_POSTGRES=1 on isolated clusters, the focused suite included worker crashes and duplicate attempts. Pytest emitted a deprecation warning about the unset asyncio_default_fixture_loop_scope.

```text
$ python -m pytest -q tests/durable/test_guard*.py tests/durable/test_crash.py
============================== 65 passed in 8.74s ==============================
$ python -m pytest -q tests/durable/test_guard_processes.py
============================== 2 passed in 3.95s ===============================
```

Disabling assertions produced the expected refusal and exit status 1.

```text
$ PYTHONOPTIMIZE=1 bash tests/durable/qualify_upgrade.sh
waiting for server to start.... done
server started
Use qualify_upgrade.sh with assertions enabled
waiting for server to shut down.... done
server stopped
Private lab retained at /tmp/maple-upgrade.OqNOcjDt
```

No defects reproduced. Contention evidence covers two workers and a synthetic effect. Client rollback leaves the upgraded schema in place.
