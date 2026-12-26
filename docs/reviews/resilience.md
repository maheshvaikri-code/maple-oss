# Phase 6 code review

Code Reviewer · G4 · d3db7d2..2f54f17 · [Brief](../briefs/resilience.md) · [Plan](../plans/resilience.md)

## Verdict

**Pass at 2f54f17.** No open blockers or majors. The original delay probe now returns the configured ceiling in both cases. The scheduler also caps resource exhaustion delays at admission. The updated listener test reaches the authorized body reader with a five-second idle timeout and verifies the shorter absolute deadline leaves the event stream empty.

## Initial review at fa70839

**[MAJOR] Criterion 4 · resolved at 2f54f17**

In `maple/task_management/fault_tolerance.py:475,497`, both exponential and adaptive calculations evaluate the power before the cap. A caller with a large retry budget can encounter an exception before admission checks the delay. Lines 483–491 also add jitter after the cap and the resource-exhaustion handler doubles the result. These existing paths bypass the protection added to the standalone backoff helper. Bound the arithmetic and enforce the final policy ceiling after all adjustments. Add regression cases for large attempts, positive jitter and resource exhaustion.

## Evidence

Focused tests run locally with the shared Python environment. Full regression and operator guidance remain integration checks.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/{autonomy/test_listener_resilience,error/test_{breaker,retry}_resilience,task_management/test_executor_resilience,test_engineering_evidence}.py
........................................................................ [ 90%]
........                                                                 [100%]
80 passed in 4.04s
```

The summary above omits pytest-asyncio's fixture loop scope deprecation warning. Independent probe with the same interpreter, forcing the largest permitted jitter sample and exercising the delay calculation directly to avoid waiting through retries.

```python
from unittest.mock import MagicMock,patch
from maple.task_management.fault_tolerance import FaultTolerantExecutor
e=FaultTolerantExecutor(MagicMock(),MagicMock())
with patch('maple.task_management.fault_tolerance.random.uniform',side_effect=lambda a,b:b):
 print(e.policy.max_delay,e._calculate_retry_delay(10))
 try:print(e._calculate_retry_delay(1024))
 except OverflowError as exc:print(type(exc).__name__,exc)
```

```text
300.0 330.0
OverflowError int too large to convert to float
```

## Recheck at 2f54f17

Same probe and focused command, in that order. The same fixture warning was present.

```text
300.0 300.0
300.0
........................................................................ [ 87%]
..........                                                               [100%]
82 passed in 4.66s
```

The new regression exercises exponential and adaptive delays at one trillion attempts, positive jitter, a doubled delay, and invalid policy rejection before failure accounting.

## Scope

Reviewed worker admission before TLS, socket interruption and restart handling, stale probe accounting, executor queue ownership and cancellation, explicit no-retry errors, and CI evidence checks. The patch adds no dependencies. Operator guidance and changelog are absent from the reviewed range.

## Final incremental review at f2e511d

**Pass.** Ingress deadline creation, acceptance and interruption now share `time.perf_counter()`. The retry scheduler and its cap assertion use the same clock. No wall-clock records or timeout values changed. Operator guidance and changelog are now present. Focused output follows, omitting the same fixture warning.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/test_clock_discipline.py tests/autonomy/test_listener_resilience.py tests/task_management/test_executor_resilience.py
.....................................                                    [100%]
37 passed in 1.37s
```
