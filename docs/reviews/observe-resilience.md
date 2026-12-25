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

## Site addendum · 25 December 2026

A fresh QA reviewer inspected the controller, probe, launcher, bootstrap, trial log and cleanup log without rerunning the workload. The evidence supports continued delivery during listener outage, twelve pending events retained on reopening, exact final content after repair and replay, temporary-root cleanup and zero OOM kills. The reviewer correctly limited this verdict to the site exercise. Sorted hashes cannot demonstrate arrival order. This trial did not restart an operating system or sender process.

The raw log omitted the monitoring decision and local buffer digest. The operator confirmed the monitored window in conversation. The controller operator verified the archived sender against the checkout before execution and measured its hash separately after the run. See the [site record](../qa/observe-resilience.md#monitored-three-host-trial--25-december-2026-1618-utc). This closes the bounded site exercise only. The earlier G6 entry verdict remains local.
