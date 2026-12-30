# Phase 46 · local verification

Private source preview on macOS, Python 3.12 and Chrome. Base 30d59e23. Application checks ran against an archive of e9653e62 with the existing Web lockfile and an offline npm cache. See [code review](../reviews/workspace.md), [independent QA](workspace-independent.md) and [security review](workspace-security.md).

## Protocol

An isolated installation of @ag-ui/client 1.0.9 used HttpAgent with the launcher URL plus /agent, the author bearer header, threadId official-1 and one initial user message asking how to reset a password. Calling runAgent with runId official-run-1 yielded the following onEvent types. The probe asserted the final message role and password content. No package or install step was added to MAPLE.

~~~text
RUN_STARTED TEXT_MESSAGE_START TEXT_MESSAGE_CONTENT TEXT_MESSAGE_CONTENT TEXT_MESSAGE_END RUN_FINISHED
HttpAgent 1.0.9 received the expected assistant answer
~~~

## Integration and browser

The first HTTP check exposed a reset reading rejected requests. Adding a Content-Length to JSON responses fixed the framing. The original tests stayed intact. A loopback check then sent 200 oversized requests. G4 also caught a lost edit during a two-tab conflict. The new regression failed before the fix. The browser now keeps one private alternative per thread.

Selected output from the request check and tools/check_applications.sh follows.

~~~text
200 oversized requests returned the expected 400 response
96 passed in 4.08s
ℹ tests 105
ℹ tests 3
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
65 passed in 0.23s
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, logout.
ℹ tests 5
Designer browser walk passed
~~~

Inspected sign-in, compose, draft, dark theme, mobile and [review screenshots](workspace.png). An initial full-page capture at 360 px repeated the header below the fold. A taller viewport captured the complete form. An isolated cached axe-core 4.14.1 scan checked WCAG A and AA rules through 2.2 in Chrome. Empty lists show no automated violations in the sampled views. This does not establish full accessibility compliance.

~~~text
signin []
compose []
draft []
alternate []
mobile []
signin []
review []
~~~

## Static and documentation checks

Black, isort, flake8, mypy and Bandit checked the six changed Python files. Local links and fragments were resolved and Mermaid diagrams rendered in Chrome across the README set, runtime and Workspace guides.

~~~text
6 files would be left unchanged.
0
Success: no issues found in 6 source files
All 239 files have proper license headers
README has all 5 required sections
11 guides 655 links 42 diagrams errors []
default 42 processed
dark 42 processed
Secret scan clean across 10 commit(s).
~~~

## Boundaries

The preview runs on a trusted machine with synthetic content. No production traffic, provider calls, deployment, hosted CI, remote sites or 24-hour soak were part of this exercise. No credential or test log containing launcher keys is included.

## Native zoom follow-up

After the independent viewport check, a separate temporary Chrome profile used default zoom level log(2)/log(1.2) for a 1280 × 900 window. Sign-in, draft and pending review all passed the horizontal fit assertion. The columns are innerWidth, outerWidth, devicePixelRatio and document scrollWidth.

~~~text
640 1280 2 640
640 1280 2 640
640 1280 2 640
~~~

## Full Python regression

Ran python -m pytest -o addopts= -q -rs with temporary PostgreSQL, NATS and the Harness drill enabled. The Python files remained unchanged during this run. The final browser changes were checked separately in the application suite. Pytest emitted the existing pytest-asyncio fixture loop scope deprecation warning. The disposable services were stopped.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7003 passed, 7 skipped, 5 subtests passed in 396.60s (0:06:36)
~~~

Ran the serialization and broker configuration files in a second environment with protobuf and without the NATS driver. This covers five environment-dependent skips. Two broker conformance cases remain inapplicable to transports without security enforcement.

~~~text
51 passed in 0.28s
~~~
