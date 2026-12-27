# Phase 19 G6 entry audit

Project Reviewer · 27 December 2026 · `0e81e54..cd992ba`

**Signed for G6 entry for the private synthetic checkout preview only.** The reviewed implementation ends at `c7fb33f`. The remaining commit adds documentation and evidence. This audit uses filed results only. The working tree was clean before filing this report.

## Acceptance evidence

The [brief](../briefs/studio-distributed.md), [work packages](../plans/studio-distributed.md) and [verification plan](../plans/studio-distributed-verification.md) agree with the delivered scope.

| Criterion | Evidence supporting acceptance |
| --- | --- |
| 1. Unattended collection | [Integrated QA](../qa/studio-distributed.md) recorded two frames before login. [Independent QA](../qa/studio-distributed-independent.md) covered scheduler delays, recovery, unavailable sources and clean SIGTERM. [Security](../qa/studio-distributed-security.md) confirmed both elevated readers are rejected. |
| 2. Scoped ingress | Independent QA recorded nine size and age trials plus duplicate, scope and replay rejection. Security reviewed aggregate fields, route, freshness and strict journal timestamps. |
| 3. Delivery | Integrated QA recorded permanent rejection followed by delivery after restart with unchanged ID. Independent QA covered chat and webhook TLS, bad trust, redirects, claim loss and quarantine. Security confirmed numeric loopback and three attempts per cycle. |
| 4. Managed decisions | Integrated QA recorded separate managed accounts, self-approval refusal, approval after restart and replay refusal. Independent QA covered competing decisions, denial, role, cluster and expiry. Native browser checks covered delivery and pause controls. |
| 5. Recovery | Independent QA verified witnessed recovery without the source, preserved IDs, exclusive publication and cleared pauses and proposals. Its recheck refused old queues at both replacement locations and rejected the prior request in fresh queues. |
| 6. Local and site failure | [Site report](../qa/studio-distributed-site.md) records monitored admission, caps and 12 frames each from Mac, aroora and KVM. All three journals showed critical then resolved after reopen. Live clients used the earlier decoder. The Phase 19 decoder processed all 36 captured frames offline. The final collector ran locally. |

## Gate record and limits

[G4](studio-distributed.md) closed the reporting privilege blocker and queue clock race. Independent QA closed QA-19-1 and security signed the corrected candidate. No open major findings or waivers identified. Integrated QA records formatting, lint, types, security checks, native browser results and this archive result.

~~~text
5978 passed, 7 skipped, 5 subtests passed in 318.62s (0:05:18)
~~~

The alternate environment exercised five conditional cases. Two transport policy cases were inapplicable. Counts overlap. [ADR 237](../adr/237-studio-distributed.md) records CISO and Head of Data co-signs. The README, [runbook](../studio-distributed.md), [Unreleased changelog](../../CHANGELOG.md) and [withdrawal instructions](../releases/studio-distributed.md) cover operation and recovery. No scope expansion identified.

Keep separate witness custody, fresh journal and queue paths, and receiver reconciliation by ID. This decision excludes remote collector deployment, external delivery, real records, failover, prolonged soak, merge and publication.
