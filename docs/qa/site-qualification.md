# Site qualification · local results

[Brief](../briefs/site-qualification.md) · [Architecture](../adr/179-site-qualification.md) ·
[Review](../reviews/site-qualification.md) · [Independent QA](site-qualification-independent.md)
· [Security and privacy](site-qualification-security.md)

## Environment

Candidate c73aa56 on one Apple Silicon Mac. PostgreSQL 17.12, loopback
NATS 2.10.29 and isolated private databases. A real Mac observer collected
local metadata. Both Linux profiles and unsupported Windows were simulated.
No SSH, production traffic, independent power domains or full-rate soak.

## S1 · workflow handoff

The first run correctly refused the former writer but lost the diagnostic.

```text
E   AssertionError: assert {'error': 'WORKFLOW_FAILED'} == {'error': 'UNSAFE_SOCKET'}
1 failed, 59 passed in 5.37s
```

Added UNSAFE_SOCKET to the safe error list. The live handoff checks
NOT_COMPLETE before work, refuses the stopped primary, detects a missing
client receipt, verifies the replay position and promotes the disposable
peer. Independent work, verification, replay and verification preserved
the submitted task and run IDs. One run and one task remained.

## S2 · archive interruption and concurrency

In a private temporary directory with the installed kit, a child exited
during publication just before linking and in a separate trial immediately
after linking. The parent attempted read, policy check and publication.
Both trials returned ARCHIVE_PENDING for all operations. This exercises
process loss only. The filesystem stayed powered on.

A six-process pool submitted 32 different versions for the same interval.
After all calls finished, retries recognized only the original winner.
A separate window checked every pin before interval verification. Omitting
the 56th batch from the verification input raised AUDIT_GAP.

```text
staged exit 73 read, policy, retry blocked; staging intact
linked exit 73 read, policy, retry blocked; staging intact
32 conflicting versions, 1 stored, 31 conflicts on retry, identical retry accepted
128 batches, 16384 events verified, missing batch detected
```

## S3 · preflight and authenticated transport

Ran the observer from the extracted kit using the verified wheel digest.
Tried a wrong digest, then executed the archive example and the workflow
guide's provisioning and process commands with synthetic roles in a
private loopback TLS cluster. A wrong issuer failed before submission.
Separate client and worker processes used different SCRAM credentials.

```text
observer Darwin arm64 3.12 2.3.0.dev0+gc73aa56
wrong build pin rejected
archive guide passed
workflow wrong issuer rejected
TLS sender -> runner -> verify -> replay -> verify preserved both IDs
```

## S4 · packaging and compatibility

[Local rehearsal](../site-qualification.md) with wheel installed in a clean
Python 3.12 environment, then expanded isolated checks on the 3.12 source,
3.11 source, 3.12 wheel and 3.12 source distribution in that order.
Expanded coverage includes test_drill under tests/harness,
test_site_preflight and the durable site_workflow, site_handoff, archive,
audit, reconcile and identity_drill tests. Enabled MAPLE_TEST_POSTGRES
and MAPLE_TEST_HARNESS_DRILL in disposable databases.

```text
48 passed in 6.03s
77 passed in 10.57s
77 passed in 10.03s
77 passed in 10.11s
77 passed in 10.08s
```

Python 3.8 initially failed at an evaluated annotation. With postponed
annotations the four new modules collected. The offline subset excluded
the handoff module and left the four database cases to Python 3.11+.
The cryptography package warned about Python 3.8 support. Pytest-asyncio
also warned about its unset default fixture loop scope.

```text
48 tests collected in 0.04s
43 passed, 4 skipped, 1 warning in 1.97s
```

Black, isort, Flake8 on changed files. Mypy on maple, changed tests
and site tools. Bandit at repository CI severity on maple and the new
tools passed after the Harness storage fix. See the security report for
the broader diagnostic scan and remaining findings in existing drills.
Pip check and pip-audit --local --skip-editable ran in the build environment.

```text
All done! ✨ 🍰 ✨
9 files would be left unchanged.
0
Success: no issues found in 135 source files
Success: no issues found in 5 source files
Success: no issues found in 2 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Final regression

Ran python -m pytest tests -q -o addopts= -rs --tb=short from a clean
c73aa56 archive with private PostgreSQL, loopback NATS and the Harness
drill enabled. Ran TestTransportFailsFast without the NATS driver and
tests/core with Protobuf separately. Two enforcement cases do not apply
to the transports under test.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
3068 passed, 7 skipped, 5 subtests passed in 323.18s (0:05:23)
5 passed in 0.02s
51 passed in 0.05s
```
