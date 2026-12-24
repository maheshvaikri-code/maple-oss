# Independent QA · two-host trial at 28cd905

[Brief](../briefs/two-host.md) · [ADR 180](../adr/180-two-host.md) · G5 QA Engineer

**Local verdict — pass.** I tested the Mac checkout and reviewed the operator's
recorded evidence for the remote steps. The operator owns the final Linux suite
and verification that the transient unit and tunnel were removed. Security
sign-off is separate.

## Mac execution

Darwin arm64, Python 3.12.16, PostgreSQL 17.12 on a private socket, NATS on
loopback. With the PostgreSQL and harness drill fixtures enabled, I ran

```sh
python -m pytest tests/harness/test_drill.py tests/durable/test_site_exchange.py tests/durable/test_site_workflow.py tests/durable/test_site_handoff.py tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_audit.py tests/durable/test_reconcile.py tests/durable/test_identity_drill.py -q -o addopts= -rs --tb=short
```

```text
89 passed in 11.14s
waiting for server to shut down.... done
server stopped
```

The first run passed. pytest-asyncio warned about its unset default fixture
loop scope. No code changes or human interventions were needed.

- **K1** — simulated both Linux directory layouts for 18, preference for 17,
  mixed major and patch versions, missing and duplicate hosts, expired reports
  and tampered artifacts. A two-host run cannot satisfy three-host preflight.
- **K2** — independent CLI processes verified matching IDs, an empty queue
  after replay, rejection of wrong logins, premature reads, a mismatched ID,
  an incomplete request body and an incorrect reply. The malformed request
  remained unanswered after the rejection.

I also called the parser directly with exercise lengths 0, 31, 32, 33 and
10,000, uppercase and Unicode values, login lengths 0, 1, 62, 63 and 64,
a leading digit, identical logins, a negative number, Unicode, and UUID
version and variant changes. The assertions produced

```text
exercise 7 as expected
client 9 as expected
request-id 3 as expected
```

## Operator evidence reviewed

**K3** — the pair transcript identifies Python 3.14.4, PostgreSQL 18.7 and
MAPLE 2.3.0.dev0+g28cd905. The controller tested a wrong password before
the successful submission. It compared IDs through replay and checked
exact results after the isolated restart. Selected output follows.

```text
workflow submit 1 0.278 s {"error": "DATABASE_UNAVAILABLE"}
exchange verify 1 0.401 s {"error": "NOT_COMPLETE"}
{'offline': True}
{'recovered': True, 'elapsed': 1.437}
{'counts': [1, 1, 1, 1], 'revoked': True, 'policy_change_detected': True}
exchange verify 1 0.244 s {"error": "FORBIDDEN"}
```

**K4** — the transcript confirms database shutdown and measured usage.
These figures describe one bounded run. They establish neither sustained
capacity nor recovery from host loss.

```text
{'no_credentials_in_lab_log': True}
{'stopped': True}
{'cpu_usec': 20279190, 'peak_bytes': 228630528, 'oom_kill': 0, 'load': 4.6142578125}
lane complete 46.61 seconds
```

The operator's full Mac log includes two driver-dependent skips, two
transport policy skips and three missing-protobuf skips.

```text
3080 passed, 7 skipped, 5 subtests passed in 315.98s (0:05:15)
```

The first separate Linux pytest run ended with `subprocess.TimeoutExpired`
after reporting shutdown. It supplies no passing suite result. The pinned
Linux dependency audit reported `No known vulnerabilities found` with
`--no-deps`. See the operator's final record for subsequent runs and
cleanup evidence.
