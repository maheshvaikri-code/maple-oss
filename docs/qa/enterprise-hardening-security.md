# Enterprise Hardening · G5 security review

**Signed off for the local increment** at `c5eb3cb..c07fc03`, excluding
README. No blocking findings. The [open risks](../risk/register.md)
remain prerequisites for production review.

- EH3 validates decoded keys and values before publish and before delivery.
  Invalid Unicode produces a generic error. Wire size, depth, route, policy
  and TLS checks remain in place. Valid supplementary characters round-trip.
- EH1 and EH2 use parameterized SQL and isolated workspace identifiers.
  The tests model removal of a capability after commit. They do not establish
  in-flight revocation, active session termination or tamper-proof audit history.
- A pattern scan of the diff and outgoing history found zero matches for
  private key headers, GitHub tokens, AWS key IDs, credential URLs and
  quoted password assignments. No new dependencies or unsafe execution paths.

Local evidence with NATS Server 2.10.29 and the durable test environment
(summary lines shown). Pytest also warned about the unset asyncio fixture
loop scope. The audit covers installed Python packages only.

```text
$ python -m pytest tests/broker/test_secure_nats.py -o addopts= -q
20 passed in 0.08s
$ pip-audit --local --progress-spinner off --timeout 5
No known vulnerabilities found
```

The database and EH4 recovery exercises were outside this review's test run.
