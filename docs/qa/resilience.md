# Phase 6 qualification · 2026-12-26

Local branch feat/runtime-resilience. [Brief](../briefs/resilience.md) and [ADR](../adr/224-resilience.md) at 3bc3e38. Base d3db7d2. No external deployment. Python 3.12 on macOS.

## Work history

- 4cfefc4, 8a3b807 and 9e9b91e introduced generation-aware probes, retry classification and one bounded executor timer worker.
- 80de1ad bounded local and enterprise request handling. fa70839 added the required CI evidence profile. Initial focused regression output follows.

~~~text
447 passed, 5 subtests passed in 160.16s (0:02:40)
~~~

- Review found a cap violation in the separate task executor. The invalid policy test also reproduced an accepted retry. Initial lint flagged an overlong request literal. Security review found the partial body test took the rejected request path.
- 88803c4 reaches authenticated event input, sets an idle timeout longer than the test deadline and checks that no event was published. 2f54f17 applies the final delay cap, bounds exponential arithmetic and rejects invalid policy values before accounting. See [code review](../reviews/resilience.md), [security](resilience-security.md) and [independent QA](resilience-independent.md).
- e7e2bb9 added [operating guidance](../resilience.md). 5c905af includes all three review records.

## Listener exercise

A loopback probe opened 36 sockets, sent an incomplete health request header to each and counted process_request_thread threads before and 100 ms after close with sockets still held. Base output followed by revised output.

~~~text
stalled workers 36
workers after close 36
stalled workers 32
workers after close 0
~~~

A separate local probe held a health response until shutdown began and released it inside the grace window. The boolean below is the listener busy flag.

~~~text
admitted during drain 200 b'{"status":"ok","service":"maple-run-server"}'
workers after graceful close False
restart cycles 50
~~~

## CI and package evidence

Executed the runtime-quality resilience step from the workflow locally and ran the evidence and workflow tests. Ran Black, isort, Flake8, mypy, Core Bandit at medium severity and license checks. Selected output at f2e511d follows.

~~~text
48 passed in 1.44s
resilience: 48 distinct passing tests
47 passed in 3.46s
All 225 files have proper license headers
All done! ✨ 🍰 ✨
225 files would be left unchanged.
0
Success: no issues found in 225 source files
CHECKS_OK
Success: no issues found in 10 source files
~~~

Offline build and installed application tests from f2e511d. The Web unittest run skipped two opt-in checks. Selected output follows.

~~~text
Distribution secret scan clean for wheel and source archive.
No broken requirements found.
96 passed in 3.87s
applications: 96 distinct passing tests
ℹ tests 105
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ tests 5
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.322s

OK (skipped=2)
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

## Capacity and clock checks

A synthetic TaskQueue with 1,024 distinct failures at 300 seconds delay exercised the actual executor limit. No requeue occurred before stop. The temporary probe initially shadowed Python's queue module and was renamed before testing.

~~~text
timers 1024 extra threads 1
duplicate Task recovery already pending
overflow Recovery failed: Retry queue full
after stop 0 extra threads 0
~~~

Two full regression runs from fa70839 and 2f54f17 found the same clock-discipline violation. f2e511d moved both scheduling and deadline comparisons to perf_counter. No changes to clock-discipline expectations. Selected output from both runs and the focused verification follows.

~~~text
E   Failed: task_management/fault_tolerance.py uses time.monotonic(). On Windows its resolution is 15.6ms, which loses sub-frame intervals; use time.perf_counter().
1 failed, 5508 passed, 7 skipped, 5 subtests passed in 296.84s (0:04:56)
1 failed, 5510 passed, 7 skipped, 5 subtests passed in 301.25s (0:05:01)
37 passed in 1.29s
~~~

## Final Core regression

Clean git archive of f2e511d with disposable socket-only PostgreSQL, loopback NATS and the Harness drill enabled. The suite emits the pytest-asyncio default fixture loop scope deprecation warning. Hosted CI, a 24-hour soak and production failover are outside this local check.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5511 passed, 7 skipped, 5 subtests passed in 298.28s (0:04:58)
~~~
