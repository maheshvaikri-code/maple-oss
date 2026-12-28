# Local AI controls verification · 28 December 2026

The [guide](../observe-ai-controls.md) describes the trusted host, file permissions, exit codes and withdrawal process. Independent reviews cover [code](../reviews/observe-ai-controls.md), [security](observe-ai-controls-security.md), [quality](observe-ai-controls-independent.md) and [scope](../reviews/observe-ai-controls-scope.md).

## Local observations

Python 3.12.16 on macOS. All usage, rate cards and evaluation scores were synthetic. The two-process race used one private budget. The first run admitted one worker. One outstanding reservation survived reopening. Replaying usage did not duplicate the charge. The worse candidate improved its average but lost 900 basis points on one case. The signed export check below used independent case identifiers and an ephemeral key. It accepted the maximum 500 pairs per export and rejected a 501st requested case.

~~~text
{"admitted": 1, "candidate": {"baseline_cost_nusd": 38, "candidate_cost_nusd": 38, "cases": 2, "failed_cases": 0, "minimum_candidate_bp": 8100, "over_budget": false, "passed": true, "worst_drop_bp": 50}, "regression": {"baseline_cost_nusd": 38, "candidate_cost_nusd": 38, "cases": 2, "failed_cases": 1, "minimum_candidate_bp": 8100, "over_budget": false, "passed": false, "worst_drop_bp": 900}, "reopened": {"available_nusd": 0, "held_nusd": 20, "limit_nusd": 20, "overages": 0, "pending": 1, "settled": 0, "spent_nusd": 0}, "settled": {"available_nusd": 1, "held_nusd": 0, "limit_nusd": 20, "overages": 0, "pending": 0, "settled": 1, "spent_nusd": 19}, "workers": 2}
verified 0 {"baseline_cost_nusd": 2500, "candidate_cost_nusd": 2500, "cases": 500, "failed_cases": 0, "minimum_candidate_bp": 9500, "over_budget": false, "passed": true, "worst_drop_bp": 0}
excess 1 Release evidence rejected.
~~~

## Regression history

The original candidate ran with disposable local PostgreSQL and NATS. A separate environment with Protobuf and without the NATS driver exercised the serialization and broker configuration suites. Two broker conformance exclusions apply to transports that make no enforcement claim.

~~~text
.......................                                                  [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6491 passed, 7 skipped, 5 subtests passed in 386.47s (0:06:26)
51 passed in 0.39s
~~~

Review then reproduced two failures. A lost result let settlement consume a second hold. An altered event or producer identifier made the original request appear new. The repairs bind the result to the original claim, check record counts and locate the same claim through an independent identity digest. Both failures have regression coverage. This does not protect against a writer who controls the database or restores a consistent older snapshot.

The revised implementation at 0ee073e9 ran with the following results.

~~~text
$ python -m pytest -o addopts= -q tests/observe tests/test_observe_{release_check,ai_trial}.py
212 passed in 3.88s
$ black --check <changed Python files>
All done! ✨ 🍰 ✨
8 files would be left unchanged.
$ mypy --explicit-package-bases --follow-imports=silent --follow-untyped-imports <changed Python files>
Success: no issues found in 8 source files
~~~

Final repository suite with PostgreSQL, NATS and harness drills enabled.

~~~text
.............................                                            [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6497 passed, 7 skipped, 5 subtests passed in 390.76s (0:06:30)
~~~
