# Enterprise qualification · first local increment

Source b2662f4, macOS, Python 3.12.16. Synthetic exercises only. See [scope and deferred gates](../enterprise-30-45.md).

## Integration

~~~text
$ python -m pytest -o addopts= -q tests/test_enterprise*.py tests/test_studio_{submissions,receipts}.py
71 passed in 0.15s
$ python tools/check_secrets.py --base $(git rev-parse d0a4773)
Secret scan clean across 6 commit(s).
~~~

Black, isort, selected Flake8 fatal checks and mypy ran on changed Python files. The first secret scan rejected an abbreviated revision. The complete base hash succeeded.

~~~text
12 files would be left unchanged.
0
Success: no issues found in 12 source files
~~~

## Real process restart and browser checks

Started two independent disposable Studio PostgreSQL lab processes sequentially using the same private directory. Sent scoped HTTP requests on loopback with the generated sessions. Confirmed completion of the first synthetic run and compared retained receipt bytes after the second process exited. Replayed the old decision before resubmission, then tried the old key against the resubmitted digest. No credentials saved.

~~~text
Two lab processes: receipt retained, queue empty, old decision 409, old key 403, identical draft pending.
~~~

All nine Studio Playwright invocations exited successfully. The final profile ran the ordinary and archive-enabled submissions flows. Inspected the dark reviewer refusal view. The browser checked both themes, keyboard, zoom, reduced motion and narrow layouts.

~~~text
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio receipt matched the independently approved digest.
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
~~~

## Bounded local measurements

Ran `python -m tools.enterprise_acceptance --iterations 100` with no provider or remote worker. Each row includes fixture setup. The measurements describe this machine under concurrent test load. Each iteration of the lifecycle check completes eleven in-memory workflows. The quality check scores four cases against both prompts and replays the candidate.

| Check | Completed | p95 ns |
| --- | ---: | ---: |
| Delivery | 100 | 1055333 |
| Review | 100 | 925792 |
| Lifecycle | 100 | 825375 |
| Quality | 100 | 291625 |

## Core installation

Built a Core wheel from a clean Git archive with uv offline. The default offline cache lacked asyncio-mqtt. Used the existing MAPLE dependency cache and a new virtual environment, unset PYTHONPATH, checked package compatibility, verified the import came from the environment with isolated Python, and invoked both installed commands. No upload. The Studio lab and qualification checks run from source.

~~~text
Checked 14 packages in 0.83ms
All installed packages are compatible
2.2.0
usage: maple [-h] [--version] [--json] [{validate,info,doctor}]
usage: maple-observe [-h] --db DB --tenant TENANT
664defa82016edb0ea99fd97e5878bca633c624f5ba67e179fb633956cf9d1a8  ../dist/maple_oss-2.2.0-py3-none-any.whl
~~~

Docker, kubectl and Helm were unavailable. No container or Kubernetes installation was attempted. The deferred 24-hour soak, independent assessment and comparative market trials remain open.

## Full repository

Ran Python pytest with configuration addopts cleared, PostgreSQL 17 on a private socket, a loopback NATS server and the Harness drill enabled. The servers shut down afterwards.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6364 passed, 7 skipped, 5 subtests passed in 384.32s (0:06:24)
~~~
