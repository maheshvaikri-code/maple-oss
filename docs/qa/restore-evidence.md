# Restore evidence qualification · 2026-12-23

[Acceptance criteria](../briefs/restore-evidence.md) ·
[Code review](../reviews/restore-evidence.md) ·
[Security](restore-evidence-security.md) ·
[Independent QA](restore-evidence-independent.md) ·
[Reproduction guide](../restore-evidence.md)

## R1–R3 · workspace snapshot, pin and cold restore

macOS arm64, PostgreSQL 17.12, private socket, synthetic data.
Tested b4d0131 with MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1.
The three modules are test_inventory, test_evidence and test_restore_evidence
under tests/durable. The pytest-asyncio plugin warned that the default
fixture loop scope is unset. Source checkout on Python 3.12 then archived
source on 3.11, followed by collection only on 3.8. The database backend
requires 3.11 or later.

```text
31 passed in 2.60s
31 passed in 2.53s
31 tests collected in 0.03s
```

Installed the wheel and source distribution separately using offline
clean environments with Python 3.12.16. Verified every entry in SHA256SUMS
and loaded the wheel module from site-packages. Ran the packaged drill
alone, then the three modules against the wheel and the source distribution.

```text
MAPLE v2.3.0.dev0+gb4d0131
1 passed in 2.41s
31 passed in 2.35s
31 passed in 2.70s
```

Repeated the installed drill with the guide's positional separator.
The first two lines show process status and stdout. The last line records
the harness verdict for the wrong digest. That invocation had empty stdout.
The backup retained the same grant and mail counts through both comparisons.

```text
0 {"matched": true, "changed": []}
1 {"matched": false, "changed": ["coordination", "grants", "mail"]}
2 pin mismatch rejected
```

## History and contention probe

In a private cluster seeded as in the drill, added 50,000 memory versions
for one key with a repeated 256-character value. Captured and compared
successfully. Held an exclusive table lock on events in a second connection.
The comparison failed at the lock timeout and matched after lock release.
Replacing only version 25,000 with JSON true changed the expected category.
This single local sample cannot predict recovery time at another site.

```text
coordination rows 50001 reference bytes 944 capture seconds 0.23
locked ledger DATABASE_ERROR seconds 3.005
changed ('coordination',)
```

## Static checks and dependency audit

Black, isort, Flake8 and Bandit on changed code, mypy on maple and the
new tests, pip check and pip-audit --local --skip-editable. The mixed-help
regression tests failed before the fix and passed afterward.

```text
3 failed, 22 passed in 0.07s
All done! ✨ 🍰 ✨
5 files would be left unchanged.
0
Success: no issues found in 132 source files
Success: no issues found in 3 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## R4 · regression

Ran python -m pytest tests -q -o addopts= -rs --tb=short on the clean
b4d0131 archive with isolated PostgreSQL, loopback NATS and Harness drill
enabled. Ran TestTransportFailsFast separately without the NATS driver
and tests/core with Protobuf available. Two transport policy cases remain
inapplicable to transports that do not enforce that policy.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2997 passed, 7 skipped, 5 subtests passed in 316.18s (0:05:16)
5 passed in 0.02s
51 passed in 0.04s
```

No changes to existing contracts, installers or dependencies. The checks
used a single host. No production deployment or 24-hour full-rate soak.
