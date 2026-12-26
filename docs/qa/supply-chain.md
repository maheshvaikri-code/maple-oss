# Phase 4 local qualification · 2026-12-26

Candidate c1c6110, base b056bde, macOS Python 3.12.16. [Brief](../briefs/supply-chain.md) · [Operator guidance](../supply-chain.md) · [Review](../reviews/supply-chain.md) · [Independent QA](supply-chain-independent.md) · [Security](supply-chain-security.md)

## What changed during qualification

The initial workflow tests found missing gates. The first integrated run at 23b925b passed with real local services, but independent review showed that an alternate npm lock could take precedence and malformed Bandit counts could pass. Added negative cases before correcting both paths. The corrected suite checks per-file counts against results and totals, and blocks alternate lockfiles before inventory and audit. Excerpts in execution order follow.

```text
7 failed in 0.05s
5393 passed, 7 skipped, 5 subtests passed in 344.21s (0:05:44)
9 failed, 23 passed in 0.38s
222 passed in 1.32s
```

## Security checks

Executed the Git and pytest shell steps from security.yml locally with main as the PR base. The focused count above also includes other workflow regression tests. Selections overlap.

```text
Secret scan clean across 31 commit(s).
193 passed in 1.71s
```

Built from a clean archive with python -m build using cached build dependencies. The initial nonisolated attempt lacked setuptools. The isolated build succeeded. Compared repeated inventories byte for byte using cmp. The Web audit used real npm 11.21.3 and disposable loopback registry responses, first an empty advisory set and then HTTP 503. The error marker stayed private.

```text
Distribution secret scan clean for wheel and source archive.
Counter({'pkg:pypi': 23, 'pkg:npm': 4})
Web audit passed.
503 fixture exit 1
Web audit failed. Check findings and scanner evidence.
```

Python audit used pip list --format=freeze --exclude-editable with strict pip-audit and no dependency resolution. The ordinary offline lookup failed. A separate process blocked DNS and connections and read cached advisory responses without freshness checks. Bandit returned 1 for low findings, which the report checker reconciled with every source file. No fresh registry verdict is claimed.

```text
No known vulnerabilities found
Python audit covered 90 packages.
Bandit covered 224 files with 52 low findings.
```

Checked Black, isort, Flake8 and mypy on all eleven changed Python files and ran the Core checks. The current asyncio fixture scope warning remains.

```text
11 files would be left unchanged.
Success: no issues found in 11 source files
All 224 files have proper license headers
All done! ✨ 🍰 ✨
224 files would be left unchanged.
0
Success: no issues found in 224 source files
CHECKS_OK
```

## Installed applications and broker checks

Ran tools/check_applications.sh offline with installed Core and Bot, then Web discovery and the connected Chromium walk. An independent reviewer's earlier run had no server at the default NATS address and failed four cases. Reran the broker conformance module against the dedicated loopback server.

```text
96 passed in 3.77s
applications: 96 distinct passing tests
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.372s

OK (skipped=2)
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
78 passed, 2 skipped in 6.69s
```

## Full regression and broker timing

Ran clean Git archives with Python 3.12, loopback NATS, socket-only disposable PostgreSQL, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. The command was `python -m pytest -q -o addopts= -rs --tb=short`. The full c1c6110 run found one failure outside the supply chain controls.

```text
tests/monitoring/test_metrics.py:797: in test_refused_is_reachable_as_a_counter_after_backpressure
    assert refused.value > 0, "backpressure did not register"
E   AssertionError: backpressure did not register
1 failed, 5404 passed, 7 skipped, 5 subtests passed in 357.34s (0:05:57)
```

A live consumer could drain the queue between sends. Commit 35204e4 holds delivery on a separate warm-up message with an event and finite timeout. The test retains all original assertions and verifies three successful sends and 37 QUEUE_FULL results, then releases delivery in cleanup. Production behavior is unchanged. See independent QA for thread scheduling coverage.

Commit 96c66ba adds only callback type annotations. Checked the metrics module together with the six new test modules after the annotation. The metrics file is outside the Core mypy job. A broader strict check returned the same 83 no-untyped-def diagnostics as the unmodified file at c1c6110. Comparing output after stripping line numbers showed no changes. This is a baseline limitation, separate from the passing Core and supply-chain file checks.

```text
213 passed in 1.53s
Found 83 errors in 1 file (checked 1 source file)
```

Full regression at 35204e4 with the synchronized test, before the callback annotation. The seven skips are listed below. The private lab services shut down after completion.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5405 passed, 7 skipped, 5 subtests passed in 356.89s (0:05:56)
```
