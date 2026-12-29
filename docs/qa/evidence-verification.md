# Phase 42 qualification · 28 December 2026

The integration run used 9733739e on macOS with Python 3.12. A disposable git archive kept the build and input changes outside the working tree. A separate environment with cryptography and its dependencies ran the verifier before installing any MAPLE wheel. Both environments used the same trusted checkout.

## Build and independent handoff

Ran python -m build --no-isolation with prepared build dependencies, python -m tools.check_distributions and python -m tools.evidence_trial with the full revision and run rehearsal-1. Then a separate test process generated a disposable signing key, signed the exact bytes from tools.evidence_statement and passed the public key and detached signature to tools.verify_evidence. No private key was saved.

Appended a newline to one input at a time and restored it after each check. The five inputs were tools/durable-ci.lock, NOTICE, setup.py, maple/core/__init__.py and apps/maple-web/package-lock.json. Each change had to produce exit 1, empty stdout and the generic error. The final check reused the original statement and signature after restoration.

~~~text
Distribution secret scan clean for wheel and source archive.
{"negative_checks":3,"release_ready":false,"verified":true}
subjects=6 baseline=accepted modified_inputs_rejected=5 restored=accepted
~~~

## Regression

Focused evidence, package, supply chain, enterprise delivery and release workflow tests, then the alternate serialization and broker configuration environment.

~~~text
193 passed in 0.41s
51 passed in 0.30s
~~~

Black, isort, Flake8 and mypy covered the changed Python files. Bandit ran at medium severity and above on all five new tools. The license and README checks and outgoing history scan passed.

~~~text
10 files would be left unchanged.
0
Success: no issues found in 10 source files
0
All 239 files have proper license headers
README has all 5 required sections
Secret scan clean across 6 commit(s).
~~~

Full pytest run with the harness drill enabled, a disposable PostgreSQL cluster on a private socket and a loopback NATS broker. Both services were stopped afterwards. The alternate run above covers the driver-absent and protobuf cases. Two transport cases lack the enforcement capability by design.

~~~text
....................................................................     [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6824 passed, 7 skipped, 5 subtests passed in 399.15s (0:06:39)
~~~
