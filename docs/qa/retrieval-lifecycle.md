# Phase 40 · Local verification

Python 3.12.16, macOS. Private temporary files contained synthetic text and opaque grants. See the [guide](../retrieval-lifecycle.md) for limitations and trust assumptions.

## Operator and installed wheel

Built a wheel from an archived checkout using cached dependencies. Installed it in an isolated environment and ran the archived trial with isolated Python. It used identical keys in three tenant and workspace combinations, replaced a grant, expired one document, deleted another and required one survivor after recovery.

A separate contention drill synchronized four spawned writers at a barrier. Each attempted revision 2 of one document and exited immediately after its result. A fresh handle verified the winning value. The drill filled the remaining 255 IDs with synthetic documents, queried with two readers and advanced time to the common deadline. These are boundary checks, not service objectives.

~~~text
{"passed":true,"restored_documents":1,"scopes":3}
writers=4 committed=1 conflicts=3 recovered=1
documents=256 overflow=rejected hits=20 unauthorized=0 live_at_deadline=0
~~~

## Failure and recovery

The crash regression exits a child at the metadata update after changing the document in an uncommitted transaction. The original checkpoint, grant and clock were usable after restart. A subsequent successful delete persisted and the previous pin was rejected.

The [initial review](../reviews/retrieval-lifecycle.md) found a physical index defect that the logical state digest missed. A damaged unique index let a deletion appear successful without replacing the original record. The fix requires a clean SQLite integrity check inside the transaction. Eight regression cases cover access through both fresh and existing handles and require unchanged bytes on refusal. This extra scan is deliberate for the bounded corpus.

## Regression

Initial hosted candidate dbc25c4c. The full suite used disposable local PostgreSQL and NATS with harness drills enabled. The separate dependency environment exercised serialization with Protobuf and broker configuration without the NATS driver. Two transport exclusions correspond to transports without enforcement claims.

~~~text
$ python -m pytest -o addopts= -q tests/autonomy tests/test_retrieval_lifecycle.py
1038 passed in 13.96s
$ python -m pytest -o addopts= -q tests/core/test_serialization.py tests/broker/test_broker_config_fidelity.py
51 passed in 0.43s
$ python -m pytest -o addopts= -q -rs
.....                                                                    [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6617 passed, 7 skipped, 5 subtests passed in 400.33s (0:06:40)
~~~

Black, isort, fatal lint, mypy and full changed-file lint results follow. Bandit at medium severity reported no findings.

~~~text
All done! ✨ 🍰 ✨
7 files would be left unchanged.
0
Success: no issues found in 7 source files
0
~~~

## Windows receipt correction

The [first Windows run](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52402106073/job/162093524114) correctly refused the POSIX-only command. Text-mode stderr added a carriage return, violating the byte contract in both command cases. The revised command writes the refusal as bytes. Both original assertions remain in place and now run under UTF-8 and UTF-16. The local full suite on b4cd3fc2 produced the following result.

~~~text
.......                                                                  [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6619 passed, 7 skipped, 5 subtests passed in 399.52s (0:06:39)
~~~
