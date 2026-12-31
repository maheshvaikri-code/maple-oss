# Web Network V2 · G6 entry review

Project Reviewer · 2026-12-30 · `3167c3c8..89ffb8a5` · Class L · Enterprise and startup profiles

**Signed for G6 entry for private development only.** The [brief](../briefs/network-v2.md), [ADR 269](../adr/269-network-v2.md), [integration plan](../plans/network-v2.md) and [qualification matrix](../plans/network-v2-qualification.md) agree on a synthetic, single-machine lab. This recommendation grants no authority to merge, publish, deploy or connect to partners.

## Acceptance audit

| Brief | Phases | Evidence and limits |
| --- | --- | --- |
| 1 · Bounded recovery | 93, 95, 102, 104, 105 | [Independent QA](../qa/network-v2-independent.md) exercised the 64-node limit, invalid graphs, hooks, budgets, interrupted claims and isolated journals. [G4](network-v2.md) confirmed the corrected offline engine test. Studio reload requires the same live lab, reconnection and a fresh grant. |
| 2 · Peer handoff | 96–101, 106, 108 | [QA](../qa/network-v2-independent.md) recovered the original offer after reply loss and checked peer expiry, rerouting, pause and stale claims. [Security](../qa/network-v2-security.md) checked tenant separation with identical UUIDs. The partner and scheduler are simulated. |
| 3 · Governed execution | 94, 103, 107, 109 | [G4](network-v2.md) observed three approved frames for each release-two topic and zero visible frames on a held job. [Security](../qa/network-v2-security.md) verified denial and content filtering. [Qualification](../qa/network-v2.md) records Connect receipts, branch approval and correlated evaluation exports. |
| 4 · Studio and rollback | 110, 111 | [Independent QA](../qa/network-v2-independent.md) checked keyboard, recovery, both themes, narrow widths and simulated zoom in Chrome. The accepted job retained release two after rollback and its branch used release one. |
| 5 · Failure and load | 112 and cross-phase checks | [Qualification](../qa/network-v2.md) separates the earlier 48-job release-one probe from the repeatable 16-job integrity test. [QA](../qa/network-v2-independent.md) also rejected altered histories. These observations establish no production capacity. |

## Scope and readiness

The diff adds the lab, tests, local check commands and supporting records. No SDK manifest, V1 implementation, extension or dependency changes appeared. The [guide](../../apps/maple-web/NETWORK-LAB.md) explains role access, storage lifetime and recovery. The [changelog](../../CHANGELOG.md) lists this work under Unreleased.

G4 and both G5 rechecks cover `06a32b1d`. All recorded findings closed. I checked the subsequent diff through `89ffb8a5` and found only documentation and screenshot evidence. The working tree was clean before this report. The range check returned

```text
$ git diff --check 3167c3c8..89ffb8a5 && echo "Diff check clean"
Diff check clean
```

This audit relies on the cited runs for test, lint, build and type evidence. The root baseline reported seven skips. Final changes received scoped Web verification. Broader browser coverage, manual assistive technology testing and production qualification remain outside this approval. The Release Manager retains the G6 checklist and final tree check.
