# Independent G5 QA for Phase 6

**Targeted verdict — PASS** for the runtime in `d3db7d2..2f54f17` on Darwin arm64, Python 3.12.16. The runtime and tests matched 2f54f17 at both rechecks.

| Brief | Executed checks | Result |
|---|---|---|
| 1 | Loopback worker saturation and recovery, failed thread start, authenticated partial body with a longer socket timeout than the absolute deadline and an empty event stream after disconnection, stalled TLS, grace expiry and restart, enterprise authorization and invalid framing | Passed |
| 2 | Overlapping probes, stale completions, exceptions, manual reset and existing clock and breaker tests | Passed |
| 3 | Duplicate submissions, capacity and active slot accounting, interruptible waits, raising callbacks, restart during discovery, retry budget, policy rejection before accounting, capped delays after scaling and jitter | Passed |
| 4 | Invalid budgets and delays, overflow and caps, declining factors, explicit prohibitions and uncertain outcomes, ordinary retry and log redaction | Passed |
| 5 | Failure injection and local evidence validator tests | Passed locally. Hosted CI, operator guidance, security review and full regression remain separate integration checks. |

## Commands and captured pytest output

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/autonomy/test_listener_resilience.py tests/autonomy/test_enterprise_server.py tests/error/test_breaker_resilience.py tests/error/test_retry_resilience.py tests/task_management/test_executor_resilience.py tests/test_engineering_evidence.py tests/error/test_circuit_breaker_clock.py tests/error/test_circuit_breaker.py tests/error/test_circuit_breaker_extended.py
........................................................................ [ 52%]
................................................................         [100%]
136 passed in 7.90s

/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/task_management/test_executor_resilience.py tests/autonomy/test_listener_resilience.py
...............                                                          [100%]
15 passed in 1.28s
```

Both runs emitted the same pytest-asyncio warning on stderr. Excerpt follows.

```text
PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
```

No functional failures observed in this scope. The second run repeated the two changed test modules. These results do not constitute release approval.

## Final incremental verification at f2e511d

**Targeted verdict — PASS.** Listener deadline creation and checks, executor scheduling and wake checks, and the executor cap assertion now use `time.perf_counter()`. Runtime and test files matched f2e511d before and after execution. Reviewed [operator guidance](../resilience.md) for limits, recovery and rollback. The same pytest-asyncio warning appeared.

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/autonomy/test_listener_resilience.py tests/autonomy/test_enterprise_server.py tests/error/test_breaker_resilience.py tests/error/test_retry_resilience.py tests/task_management/test_executor_resilience.py tests/test_engineering_evidence.py tests/error/test_circuit_breaker_clock.py tests/error/test_circuit_breaker.py tests/error/test_circuit_breaker_extended.py tests/test_clock_discipline.py
........................................................................ [ 45%]
........................................................................ [ 91%]
..............                                                           [100%]
158 passed in 7.75s
```
