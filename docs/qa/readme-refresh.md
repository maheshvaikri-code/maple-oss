# README refresh verification

29 December 2026 · Local checkout. Follow the [scope](../briefs/readme-refresh.md), [navigation decision](../adr/258-readme-refresh.md) and [plan](../plans/readme-refresh.md).

## Work history

The first product commit facf0047 moved the long reference and installed the supplied logo pair. a5d3675e added direct links to all eleven comparison rows and explained Studio key handling. c2702fca clarified identity boundaries. The app, companion and launch packages followed in 62d0bcdc, 1429504a and 3dd6407a. d76dfce5 tightened the example calculator after review. The independent [QA report](readme-refresh-independent.md) covers inbound links, translations and the first commands in all eight companion guides.

## Onboarding and applications

Installed Core editable in a new temporary virtual environment. Ran doctor, the Python exchange and the synthetic Harness suite. Added the durable and security extras, started the local Studio submissions launcher with PostgreSQL 17, captured only the names of returned fields and closed stdin with a newline. The qualification runner completed all batches. Selected output follows.

~~~text
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
worker Hello, MAPLE!
0 ['approvalKey', 'author', 'reviewer']
completed_batches 3 release_ready False
~~~

The development environment ran all twelve Python fences from the main guide and runtime reference in individual processes with temporary synthetic credentials. All exited zero, including the revised calculator assertions. The Connect inventory returned 195 distinct operation names. The worker example used a private loopback NATS server on a different port to isolate the check.

~~~text
echo-worker ready. Press Enter to stop.
echo-worker replied: Hello, MAPLE!
~~~

Installed the existing locked Web dependencies offline in a temporary copy. Built TypeScript and exercised the documented changes to the sample offers using Playwright in Chrome on an ephemeral loopback port. The columns show budget, days and displayed recommendation.

~~~text
5000 7 Northstar Supply
5000 12 Apex Industrial
3800 12 No match
~~~

Rendered each Mermaid fence in Chrome with the locally cached Mermaid 11.12.2 bundle for both themes. Checked relative Markdown links, fragments and logo paths. External links, hosted publishing, paid providers and production systems were outside scope. The absent n8n client prevents live workflow testing.

~~~text
10 guides 447 links 29 diagrams errors []
default 29 processed
dark 29 processed
README has all 5 required sections
All 239 files have proper license headers
~~~

## Regression

The full pytest run used private PostgreSQL, loopback NATS and the Harness drill. It ran during the documentation edits. A separate targeted check followed the final example change. The repository has an existing pytest-asyncio fixture-scope warning.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6938 passed, 7 skipped, 5 subtests passed in 420.72s (0:07:00)
28 passed in 0.15s
~~~

A separate environment with protobuf and no NATS driver covered the five environment-specific skips in serialization and broker configuration. Two conformance cases remain inapplicable to the transports.

~~~text
51 passed in 0.28s
~~~
