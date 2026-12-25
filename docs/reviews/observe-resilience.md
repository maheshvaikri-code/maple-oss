# Observe resilience · independent review

Three fresh reviewers evaluated 2bfeab4..88d6650 against the [brief](../briefs/observe-resilience.md). No blockers or major findings. Local scope only.

G4 code review checked order per replica, receipts, recovery, lifetime, responder authorization and explicit forwarding. Python 3.12 output

```text
Ran 22 tests in 0.494s

OK
```

G4 security review accepted the operator trust boundary in ADR 199. Zero matching secret patterns in the targeted scan and no dependency changes. Python 3.9 could not import existing gateway annotations. Supported Python 3.12 output

```text
Ran 22 tests in 0.516s

OK
```

G5 independent QA ran the operations and resilience tests and a separate lost-receipt and outage probe. The first probe hit the 60 request gateway budget. After accounting for the limit and restarting collectors, the independent probe reported

```text
50 passed in 3.84s
{'attempted': 41, 'confirmed': 41, 'failed': 0, 'pending': 0}
lost receipt + second outage + restart: 101 exact rows per ledger
```

The rate limit remains in force. These tests do not measure sustained throughput. See [qualification](../qa/observe-resilience.md).

The independent project reviewer approved local G6 entry for private qualification at 817300b after verifying the brief against the artifacts and confirming only documentation changed since 88d6650. The reviewer did not rerun tests. Site admission, monitored three-host evidence, protected merge council and release remain open.
