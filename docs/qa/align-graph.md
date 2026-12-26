# Enterprise Merge Council · independent QA · 2026-12-26

**QA verdict — PASS for source merge** of `7783d26..d890ea47210b253ff3a1d1a95c655a902b8697f8`. No blocking findings in the targeted regression. Both enterprise and startup profiles are enabled in the repository brief. Security and promotion decisions are separate.

## Checks against the briefs

| Scope | Cases exercised | Evidence |
| --- | --- | --- |
| Foundation and local execution | Invalid and duplicate policy JSON, deadline rollback, denial precedence, agent stages, workflow routing, synthetic invoice review and recovery | Python suite |
| Distributed execution | Guarded authority, stale ownership, branch failures, revocation and separate processes competing for a reviewed effect | Python suite with real PostgreSQL |
| Integrations | Replay and failures, Connect enforcement, redaction, decision and cost tracing | Python suite |
| Graph Designer | Server and studio controls, version pinning, routing, keyboard and narrow-screen interaction, audit access | Python, canvas and browser suites |
| Qualification | Repeat installation, legacy receipt and pending work, retirement and rollback | Upgrade rehearsal |
| Operations | HTTP boundaries, telemetry, process contention, quota restart and storage failure, health, reports and console | Python suite |

## Independent execution

Used Python 3.12.16 from `/tmp/maple-durable-1223/env/bin`, PostgreSQL 17.12 and `PYTHONPATH=$PWD`. Set `MAPLE_TEST_POSTGRES=1` with a fresh private Unix socket, disposable postgres owner and no TCP listener. All 25 changed Python test modules ran. pytest-asyncio emitted a deprecation warning for unset `asyncio_default_fixture_loop_scope`.

```sh
python -m pytest -p no:cacheprovider -o addopts= -q $(git diff --name-only 7783d26..d890ea4 | grep '^tests/.*/test_.*\.py$')
```

```text
368 passed in 3.99s
waiting for server to shut down.... done
server stopped
```

`bash tests/durable/qualify_upgrade.sh` ran in a second isolated lab. Output excerpt follows.

```text
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
waiting for server to shut down.... done
server stopped
```

`node --test tests/designer/canvas.test.mjs` and `node tests/designer/browser.mjs` produced these results.

```text
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 29.706
Designer browser walk passed
```

This targeted vote excludes independent repetition of the full legacy/NATS suite, wheel qualification, soak and live release checks. No deployment or publication was performed.

## Public source merge reassessment · b86260f..cbd6ab0

**QA verdict — PASS** at `cbd6ab0c52bc8ba016f033ad6782e17f40a95b4c`. Only the operations console test changed. The POSIX path retains publication, deduplication, tenant isolation and trace assertions. The other path now checks the existing Ledger refusal and absence of a created file. Both execute the CLI and redaction assertions.

Python 3.12 on macOS, same environment as above. Output excerpts from `python -m pytest -p no:cacheprovider -o addopts= -q tests/operations` and a separate invocation of `test_report_check_and_ledger` with a pytest collection hook substituting `SimpleNamespace(name="nt")` for the test and ledger modules’ local `os` bindings, respectively.

```text
53 passed in 1.08s
1 passed in 0.05s
```

The simulation exercises the refusal branch only. Native Windows verification remains a CI check.
