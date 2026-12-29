# Phase 41 · Migration verification

The [guide](../workflow-interop.md) describes the supported input, output and operating limits. The independent reports cover [code](../reviews/workflow-interop.md), [security](workflow-interop-security.md), [quality](workflow-interop-independent.md) and [scope](../reviews/workflow-interop-scope.md).

## Synthetic corpus and graph enumeration

The Core trial translated six fixed inputs, executed the compiled graphs, checked eight rejections and induced a branch failure. The standalone Web suite checked independently declared plans against the Core-generated vectors, used the built networks entry point and tested drift and failure. The four-node sweep enumerated every subset of the 12 possible directed edges between distinct nodes. Independent expected sets included exactly 24 chains and 12 diamonds. Both target representations reconstructed every accepted edge.

For a separate local browser check, packed the existing private SDK offline and extracted it outside the checkout. Node imported the package networks entry point. Playwright intercepted requests on a disposable offline page and served the same package modules from disk. The six synthetic networks ran with one token per node. Each handler checked its dependency results, and the test compared output, token counts and steps between Node and Chrome. This local browser check is separate from the hosted Node tests.

~~~text
{"cases":6,"failed_branch_blocked":true,"passed":true,"rejected":8}
{"chrome":"159.0.8154.113","cases":6,"steps":41,"matching":true,"external":0}
graphs=4096 accepted=36 rejected=4060 changed_edges=0
~~~

## Local checks

Python 3.12.16 on macOS, Node 24.24.0. The full suite uses disposable PostgreSQL, NATS and the harness drills. An alternate environment exercises serialization with Protobuf and broker configuration without the NATS driver. Two conformance exclusions apply to transports without enforcement claims.

~~~text
$ npm test
ℹ tests 105
ℹ suites 0
ℹ pass 105
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1544.681875
$ node --test tests/workflow-parity.mjs
ℹ tests 3
ℹ suites 0
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 265.641167
$ python -m pytest -o addopts= -q tests/test_workflow_migrate.py tests/test_workflow_parity.py tests/test_enterprise_delivery.py tests/autonomy/test_graph*.py
118 passed in 3.15s
$ python -m pytest -o addopts= -q tests/core/test_serialization.py tests/broker/test_broker_config_fidelity.py
51 passed in 0.39s
$ python -m pytest -o addopts= -q -rs
....................................................................     [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6680 passed, 7 skipped, 5 subtests passed in 384.58s (0:06:24)
~~~

Black, isort, fatal lint, mypy and full changed-file lint ran on the four changed Python files. The initial review hit an error in the shared coverage database. A separate run with a private coverage file generated its HTML report successfully. The final line below is from that focused run.

~~~text
All done! ✨ 🍰 ✨
4 files would be left unchanged.
0
Success: no issues found in 4 source files
0
============================== 61 passed in 6.65s ==============================
~~~
