# Distributed hardening qualification · December 23

Tested source e3189f4 in a clean archive on one macOS arm64 machine.
The unrelated README edit was excluded. This validates a development
increment. See the [brief](../briefs/distributed-hardening.md),
[code review](../reviews/distributed-hardening.md),
[security review](distributed-hardening-security.md) and
[independent QA](distributed-hardening-independent.md).

## Acceptance evidence

1. Live NATS 2.10.29 and nats-py 2.17.0 with temporary certificates.
   Both directions exchanged messages. The broker denied a reverse
   publish and unauthorized subscription. The handler boundary refused
   spoofed, malformed and guarded messages. The digest regression
   failed before the fix and passed after it.
2. PostgreSQL 17 primary and physical standby on private sockets. With
   the original server stopped, the standby report detected wrong ledgers,
   missing fencing and a future WAL position. The matching case had no
   reported blockers and remained in recovery. The retention report held
   incomplete histories and unresolved tasks.
3. Separate database logins raced versioned updates and transferred a
   checkpoint. The former owner was denied even with the current revision.
4. The combined handoff test sent an authenticated notice, linked spans,
   checked the durable owner and counted a replayed evaluation once.
   A forced SQLite failure rolled back the replay slot and counter together.
5. Installed the base wheel in a new Python 3.12 environment and ran both
   guide snippets. Verified archive checksums and inspected both wheel and
   sdist contents. Added the optional drivers and test runner, extracted
   tests, tools and pytest settings separately from the source archive
   and executed the new tests against site-packages. The earlier run without
   pyproject.toml passed with unregistered marker warnings. Including the
   repository settings resolved those warnings.

## Frozen regression and alternate environments

Run python -m pytest tests -q -o addopts= -rs --tb=short with the private
database, live NATS and Harness drill enabled. The next two results are
the missing-driver transport tests and the Core suite with Protobuf.
Two policy checks apply only to enforcing transports. The secure channel
has its own live enforcement tests. The last result is the installed wheel.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2939 passed, 7 skipped, 5 subtests passed in 311.03s (0:05:11)
5 passed in 0.02s
51 passed in 0.05s
59 passed in 1.90s
```

Selected offline tests ran on Python 3.8 and 3.11. The six live service
cases were deselected here and exercised on Python 3.12. Existing warnings
concern pytest-asyncio configuration and Python 3.8 cryptography support.
The remaining lines cover formatting, lint, mypy, Bandit, pip check and
the local pip-audit run on the new modules and their tests.

```text
99 passed, 6 deselected, 1 warning in 0.15s
99 passed, 6 deselected in 0.09s
All done! ✨ 🍰 ✨
10 files would be left unchanged.
0
Success: no issues found in 127 source files
Success: no issues found in 6 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```
