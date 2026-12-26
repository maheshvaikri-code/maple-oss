# Independent Compliance Officer review

**PASS for public source merge only** · `7783d26..50bd68c` · 2026-12-26

I reviewed the guardrail, graph and enterprise operations briefs against the source diff. I found no compliance blocker to publishing these source changes under the existing Apache 2.0 license. This vote does not grant permission to publish, deploy or process production data.

- The added QA screenshots show a synthetic invoice graph and aggregate service statistics. Neither displays session links, personal records or credentials. The diff adds no workspace database or runtime log. The packaging change in pyproject.toml adds local Designer assets without changing dependencies.
- Designer uses a temporary workspace by default. Explicit SQLite stores retain graph and policy snapshots readable by auditors. The launcher prints private session links to the terminal. Keep terminal capture private. The browser uses a local API. README badges load externally when rendered.
- PostgreSQL guard_runs stores inputs, checkpoints and reviewer information. guard_events retains actor and evidence references. These are protected operational records under ADR 214. GuardTrace.durable projects timing and coded transitions without copying actors, evidence or checkpoints into Observe. The host must use opaque identifiers.
- Operations telemetry validates six fields, limits history and supports bounded JSONL rotation. Tracer and sink export are host choices. Export errors increment counters without recording exception text. No new mandatory remote processor was identified.
- Qualification uses synthetic data and disposable accounts. Personal-data consent and deletion tests do not apply to that scope. PostgreSQL has no automatic purge. Before any personal-data use, establish processing purpose and basis, approved residency and retention, then verify deletion across stores, backups and exports. No production or regulatory sign-off.

## Local evidence

`git diff --stat 50bd68c -- maple tests` returned no output. I ran the focused tests against this matching source tree.

```text
$ PYTHONDONTWRITEBYTECODE=1 ../maple-oss/.venv/bin/python -m pytest -q -p no:cacheprovider tests/{operations/test_telemetry,observe/test_guardrails,designer/test_studio}.py
============================== 63 passed in 4.15s ==============================
```

Pytest also warned that asyncio_default_fixture_loop_scope is unset. This review did not rerun the full suite or live infrastructure.

## Follow-up for b86260f..cbd6ab0

**PASS for public source merge only.** The sole change in tests/operations/test_operations_console.py keeps synthetic fixtures and the POSIX assertions. On other platforms it checks the existing refusal in maple/observe/ledger.py lines 30–31 and verifies that no storage path was created. No new personal data, external flow, dependency or runtime change. I inspected the non-POSIX path statically and ran the test file locally on POSIX.

```text
$ PYTHONDONTWRITEBYTECODE=1 ../maple-oss/.venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider tests/operations/test_operations_console.py
.....                                                                    [100%]
5 passed in 0.05s
```
