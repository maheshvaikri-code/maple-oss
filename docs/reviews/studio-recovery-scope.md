# Phase 23 • Independent G6 entry

[ROLE: Project Reviewer] · 27 December 2026

**Approved for private synthetic qualification of `33e256f32445656db79aa72266a11a1fdbd3888b` only.** I compared `c6c73cf..33e256f` with the [brief](../briefs/studio-recovery.md), [ADR 241](../adr/241-studio-recovery.md) and [plan](../plans/studio-recovery.md). I checked the reports and local regression log and reproduced the archive digest. I did not repeat the site job or run the suite myself.

| Criterion | Evidence |
|---|---|
| 1. Gateway | [Independent QA](../qa/studio-recovery-independent.md) observed one abandoned reservation after execution. A new process acquired epoch 2 after expiry, retried once on the other worker, completed 12 jobs and rejected obsolete settlement. |
| 2. Writer and combined loss | Writer replacement retained the answer at epoch 1 with zero retries. Combined loss required one retry at epoch 2. Both retained three events. The 24 focused tests covered WAL replay, five-table parity, shutdown uncertainty and retirement of the original directory. [G4](studio-recovery.md) also injected a discrepancy after fencing and confirmed the standby stayed in recovery. |
| 3. Workers | MAPLE agents dispatch to fixed arithmetic interpreters. Independent probes found zero environment entries, a 45-second alarm, five CPU seconds, 32 descriptors and zero core and regular file growth limits. [Security](../qa/studio-recovery-security.md) requires a trusted local account because the PostgreSQL socket remains accessible to that account. |
| 4. Source and site | The verifier rejected tampering and wrong revisions. [Qualification](../qa/studio-recovery.md) records the same verified Mac build and matching worker command digests for both Linux hosts. The combined trial completed 12 jobs with one retry and two clean worker exits. Only arithmetic ran remotely. The monitoring window closed. |
| 5. Operations | The [README](../../README.md#features-and-capabilities) covers the ecosystem and phases 1–23. The [guide](../studio-recovery.md), [changelog](../../CHANGELOG.md) and [withdrawal record](../releases/studio-recovery.md) explain verification, limits and return to `c6c73cf`. |

## Completion checks

I reproduced the archive hash using Git with replacement refs disabled and `tar.umask=0002`. The candidate contains 2,596 tracked files. The full local pytest log and my SHA-256 check yielded the following results.

~~~text
6177 passed, 7 skipped, 5 subtests passed in 360.13s (0:06:00)
fb8063f607adc42e8186b82783c8f2530e1be00bcab4495b5790b1d617fcc97a  -
~~~

The QA record adds an overlapping run (`51 passed in 0.39s`) for the five dependency-related skips. Two cases require a security capability the transports do not advertise. No recovery tests skipped. QA records clean formatting, fatal lint, type and secret checks. Security reviewed the scanner findings and cached advisory results. Refresh advisories before any release.

No open blockers, major findings, vetoes, waivers or scope changes. The implementation remained unchanged after G4. The SDK, dependency set and package version are unchanged. Only gate records followed the tested candidate through `8ea01a3`. The checkout was clean before this report. The Release Manager must file the remaining records and recheck the tree at closeout.

This verdict grants no merge, publication, deployment or additional remote access. The exercise establishes neither loss of the Mac nor physical database fencing, sustained availability or tenant isolation.
