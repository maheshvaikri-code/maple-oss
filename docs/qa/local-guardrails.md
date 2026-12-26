# Local guardrails verification · 2026-12-25

The [brief](../briefs/local-guardrails.md) covers local Phases 2–4. The code candidate is 8412478. Synthetic local macOS runs used Python 3.12.16 with a Python 3.11.18 cross-check. No provider keys, live payments, partner endpoints or remote machines were used.

## Review and fixes

1. A new negative test against the static distributed compiler produced `E   Failed: DID NOT RAISE DurableError`. Rejection of local boundaries restored the compiler contract.
2. Independent code review and QA reproduced a child payment using the old amount after its parent changed. Security review reproduced mutable resume data crossing sibling handlers. A branch pause following a persisted retry returned a version conflict. The three new tests first reported `3 failed, 22 deselected in 0.03s`. The engine now compares starting input digests before child re-entry, snapshots guarded resume values, and carries the last batch-owned checkpoint into pause handling.
3. Additional tests exposed missing visit counts and a removed guard on resume. A loop probe then printed `E   assert [1, 2, 3] == [1, 1, 2]` for the initial save and two sequential commits. Transition saves now count the committed visit once.

See the [G4 code report](../reviews/local-guardrails-code.md), [G5 security report](../reviews/local-guardrails-security.md) and [G5 QA report](local-guardrails-independent.md) for initial failures, reproductions and rechecks.

## Checks on 8412478

The focused selection included all six stage, binding, agent, workflow, invoice and graph test files plus tests/durable/test_graph.py with the marker expression not durable. Python 3.11 and 3.12 each reported the same summary below. The second line is the Python 3.12 autonomy suite. Black, isort, flake8, mypy, Bandit and the header check ran against maple. No dependency declarations or locks changed from 7783d26. The saved main audit reported no known vulnerabilities. The candidate did not query a live advisory service.

```text
166 passed, 3 deselected in 0.17s
873 passed in 50.29s
All 201 files have proper license headers
201 files would be left unchanged.
0
Success: no issues found in 201 source files
```

## Packaging and restart

Built a source archive and wheel from the Git snapshot using the existing package version and cached build tools. Installed the wheel into an isolated target without dependency downloads. Ran [both examples](../local-guardrails.md) outside the source directory. A separate two-process probe used a file checkpoint, interrupted the invoice, granted review without resuming, then restarted. The old grant was unavailable. The new process required a new grant before dispatch and rejected a second resume.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Wheel invoice and agent policy examples passed
Process 1 granted review, receipts 0
Process 2 required fresh review, receipts 0
Fresh grant consumed once, receipts 1
```

## Local timing sample

One no-op payment node, amount 9999, in-memory checkpoints, 100 warm-up executions followed by 1,000 wall-clock samples per variant. The guarded variants used the invoice rule. Construction and compilation were excluded. Other tests ran concurrently. These are development observations without a service-level target.

```text
plain median 21.9 us p95 24.1 us
guarded median 51.9 us p95 59.2 us
graph median 54.1 us p95 59.6 us
```

## Full-suite history

The first worktree run at 9ffad64 and the run started at 1c30d4a finished while review continued. The next clean archive of 8412478 placed TMPDIR inside the source directory. The installer correctly refused nested destinations. The ten failures were in tests/test_doctrine_packaging.py. I moved the temporary directory outside the source archive and reran the installer tests. No test or installer logic changed.

```text
4822 passed, 7 skipped, 5 subtests passed in 335.37s (0:05:35)
4827 passed, 7 skipped, 5 subtests passed in 321.95s (0:05:21)
10 failed, 4818 passed, 7 skipped, 5 subtests passed in 332.42s (0:05:32)
error: source and target must not nest (installing into a subdirectory of the source re-ingests itself on rerun)
20 passed in 0.40s
```

The final verification uses a clean archive of 8412478 with a sibling temporary directory. An isolated PostgreSQL cluster listens only on a private Unix socket. A temporary NATS server listens on a random loopback port. MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL are enabled. The command is `python -m pytest -q -o addopts= -rs --tb=short`. The seven environment-specific skips cover two unavailable-driver paths with NATS installed, two transport security assertions on transports without that capability and three optional protobuf tests without protobuf installed.

```text
4828 passed, 7 skipped, 5 subtests passed in 334.69s (0:05:34)
```
