# Phase 39 · Verification history

Tested on macOS with Python 3.12.16. The [operator guide](../connect-qualification.md) describes the supported boundary. Independent checks cover [implementation](../reviews/connect-qualification.md), [security](connect-qualification-security.md), [behavior](connect-qualification-independent.md) and [scope](../reviews/connect-qualification-scope.md).

## Source and installed wheel

Built the unchanged runtime from an archived checkout with cached build dependencies and installed the wheel in a fresh virtual environment. The installed check used isolated Python outside the repository with the three scripts copied into a separate tools directory. The source and installed inventory commands returned byte-identical JSON. The count, distinct operation names and SHA-256 digest of the inventory including the trailing newline follow.

~~~text
195 195 41612a25b5b671c25bba02581099158b3e2c01faf24d1a2b89e2e130fbb263a3
~~~

Only three handlers were invoked. Each used a separate temporary directory. Tests also cover declaration drift, modified fixtures, output floods, timeouts, worker cleanup, wrong receipts and partial failure. Review reproduced a source receipt encoding dependency. The corrected source command under UTF-16 and the isolated installed command returned identical bytes. No Docker engine was available on this Mac. The hosted installation job must run the actual restricted Docker check before merge.

~~~text
{"checks":9,"connectors":3,"passed":true}
$ python -m pytest -o addopts= -q tests/connect tests/test_connect_{qualification,probe,installation}.py tests/test_enterprise_installation.py
1276 passed in 4.93s
$ mypy --explicit-package-bases --follow-imports=silent --follow-untyped-imports <changed Python files>
Success: no issues found in 5 source files
~~~

## Full regression

Disposable PostgreSQL, local NATS and harness drills enabled. A separate environment with Protobuf and without the NATS driver exercised the serialization and broker configuration suites. Two broker conformance exclusions correspond to transports without security enforcement.

~~~text
51 passed in 0.30s
..................................................................       [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6534 passed, 7 skipped, 5 subtests passed in 385.72s (0:06:25)
~~~
