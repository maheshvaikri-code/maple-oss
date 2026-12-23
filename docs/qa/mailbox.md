# MAPLE mailbox 0.1 qualification

Local evaluation on December 23, 2026. Runtime, tests, packaging and
fixtures from d2f9d9a. The local build stamps the package version only.
The guide and verification notes accompany the build. All network checks
ran on one Mac. No WorkBox installation or production peer was exercised.

## Acceptance

| Brief | Evidence |
| --- | --- |
| M1 Address | Display, normalized pair, encoded URL, malformed input and legacy-only separator tests |
| M2 Context | UTF-8 limits at 65,535, 65,536 and 65,537 bytes, nested references, invalid JSON and independent request limits |
| M3 Delivery | Authenticated host facts, wrong route, conflicting duplicate, late ACK, unrelated result and status independence |
| M4 Compatibility | Unchanged revision 3 suite, local HTTPS run, bridge trace below and private-field regression |
| M5 Distribution | Core matrix, Draft 2020-12 checks, wheel and source installations and regression suite |

Independent code review, security and QA found nested private keys could
cross packet boundaries. Corrected and verified before packaging. The
review runs had 185 tests. The final portable privateNotes vector brings
the count to 186. Hosts must still authorize free text and persist mapping
rows, duplicate keys and receipts in the appropriate transactions.

## Test output

Run python -m pytest -q -o addopts= tests/mailbox in the source repository.
For the matrix add tests/core. The following excerpts are the mailbox run
and then combined runs on Python 3.8, 3.11 and 3.12 in order.

```text
186 passed in 0.07s
234 passed, 3 skipped, 1 warning in 0.13s
234 passed, 3 skipped in 0.11s
237 passed in 0.12s
```

The first two combined environments lack Protobuf. The third includes it.
There were pytest-asyncio configuration and Python 3.8 cryptography
deprecation warnings. No runtime dependencies were added.

## Revision 3 fixture

The unmodified AgentInbox suite ran separately with python -m unittest -v.
All 13 source file digests matched after testing. Its two_servers.py --tls
run used independent SQLite files and verified local certificates for
24 checks. These are the original application's tests. The subsequent
bridge exercise used the new adapter in four process lifetimes.

```text
Ran 16 tests in 3.677s

OK
  "outcome": "PASS"
}
Python 3.12.16
1 revision 3 committed the task, receipt dropped
2 restart, identical task bytes, inbox items=1, changed duplicate=409, result queued
3 restart, unrelated result rejected, TASK_RESULT validated for research#aroora.ai, late ACK=DELIVERED
4 restart, result and receipt replay byte-stable, mapping rows=2
reverse task, native result linked to original revision 3 row, recipient=harabot||autonetes.ai
```

## Schemas and packaging

The reference JSON Schema validator ran in an isolated test environment.
Two private-key cases and one negotiation case need protocol validation
beyond structural schema checks. The installed wheel ran the guide and
test_conformance.py. The source distribution ran the full mailbox suite
from an external test directory with the fixture in its repository-relative
location. The first external collection had placed the fixture one directory
too high. Correcting that staging path required no test or product changes.

```text
envelope 9 valid
requires protocol check 8 INVALID_PAYLOAD
requires protocol check 14 UNSUPPORTED_OPERATION
requires protocol check 15 INVALID_PAYLOAD
packet 2 valid
MAPLE v2.3.0.dev0+gd2f9d9a
Verified base wheel, packaged files and 9 complete envelopes
...........................                                              [100%]
27 passed in 0.16s
186 passed in 0.21s
```

## Quality

Black, isort and Flake8 covered the mailbox modules and tests. Mypy checked
MAPLE and mailbox tests. Bandit scanned the new modules. pip check and
pip-audit ran on the local environment, excluding the editable package.
No claim about all optional extras or a deployed system is implied.

```text
All done! ✨ 🍰 ✨
11 files would be left unchanged.
0
Success: no issues found in 123 source files
Success: no issues found in 6 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Full repository regression

Ran python -m pytest tests -q -o addopts= -rs --tb=short from a clean
archive of d2f9d9a with isolated PostgreSQL, loopback NATS and the Harness
drill enabled. These are test facilities only. The separate Core matrix
exercised Protobuf. A driver-absent environment exercised TestTransportFailsFast.
Two policy checks do not apply to transports without enforcement.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2878 passed, 7 skipped, 5 subtests passed in 307.06s (0:05:07)
5 passed in 0.02s
```
