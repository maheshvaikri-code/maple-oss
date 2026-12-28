# Operational verification · 28 December 2026

Read the [operator guide](../enterprise-verification.md) for scope, isolation and units. Independent records cover [implementation](../reviews/enterprise-verification.md), [security](enterprise-verification-security.md), [quality](enterprise-verification-independent.md) and [scope](../reviews/enterprise-verification-scope.md). The [three-host trial](enterprise-gateway-site.md) used the previously merged gateway path.

## Local setup and fixtures

A temporary toolchain cleanup had left the earlier Python library and PostgreSQL support directories incomplete. Created a separate Python 3.12.16 environment from the project dependencies and PostgreSQL 17.12 installation from the same distribution, verified the archive SHA-256 and compared the server executable with the previous installation. The Mac lacks a local Docker engine. The dedicated hosted installation job tests a disposable local cluster.

The session drill checked individual revocation, a concurrent role downgrade with one losing update, suspension, an unaffected observer in another workspace and complete audit order. The restore drill verified all source capacity rows, a tampered snapshot refusal and a fresh write. The load run checked 10,000 two-step in-memory executions with eight workers. These are individual samples. They do not establish service objectives or competitor rankings.

~~~text
$ python -m tools._enterprise_access
{"audit_events": 15, "live_sessions": 1, "logins": 4, "refusals": 6, "stale_conflicts": 1}
$ python -m tools._enterprise_restore
{"recovered_rows": 3, "recovery_ns": 342684958, "tamper_refusals": 1, "writes_verified": 1}
$ python -m tools._enterprise_load --runs 10000 --workers 8
{"elapsed_ns": 380771958, "p50_ns": 36500, "p95_ns": 42917, "p99_ns": 67292, "platform": "darwin", "python": "cpython-3.12", "runs": 10000, "workers": 8, "workflows_per_second": 26262.438159902522, "workload": "tenant-invoices-v1"}
~~~

## Regression checks

The shell admission test exposed a legacy Bash behavior where errexit alone did not stop a compound conditional from reaching Docker. The runner guard now exits explicitly. Independent review found that the initial installer accepted inconsistent doctor output. The corrected gate requires the exact eight runtime checks, each literally true, an explicit success status and a closed set of report fields. The focused run includes PostgreSQL, access, workload, installation and workflow contract tests.

~~~text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/test_enterprise_{restore,access,load,installation}.py tests/test_{ci_workflows,gate_workflows,durable_workflow}.py
65 passed in 3.59s
~~~

## First hosted installation

[Hosted run 52318025020](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52318025020) exercised the initial 6be6be48 revision on Linux. This predates the stricter doctor validation. The same checks must pass again on the final head.

~~~text
job.batch/maple-installed condition met
Installed Docker and restricted Kubernetes checks matched
No known vulnerabilities found
{"audit_events": 15, "live_sessions": 1, "logins": 4, "refusals": 6, "stale_conflicts": 1}
{"recovered_rows": 3, "recovery_ns": 311374850, "tamper_refusals": 1, "writes_verified": 1}
~~~

The initial full local run used private PostgreSQL and loopback NATS. Its output follows.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6407 passed, 7 skipped, 5 subtests passed in 411.82s (0:06:51)
~~~

## Same-host comparison

A separate invocation compared the 10,000-run workload with the captured baseline and exited zero. Neither run qualifies other hardware or a distributed system.

~~~text
{"elapsed_ns": 375178584, "p50_ns": 35875, "p95_ns": 39542, "p99_ns": 65208, "platform": "darwin", "python": "cpython-3.12", "runs": 10000, "workers": 8, "workflows_per_second": 26653.97340483592, "workload": "tenant-invoices-v1"}
~~~
