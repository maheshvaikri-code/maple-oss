# Web Network · G6 entry review

Project Reviewer · 2026-12-30 · `3167c3c8..89ffb8a5` · Class L · Enterprise and startup profiles

**Signed for G6 entry for private development only.** The [brief](../briefs/web-network-lab.md), [ADR 269](../adr/269-web-network-lab.md), [integration plan](../plans/web-network-lab.md) and [qualification matrix](../plans/web-network-lab-qualification.md) agree on a synthetic, single-machine lab. This recommendation grants no authority to merge, publish, deploy or connect to partners.

## Acceptance audit

| Brief | Phases | Evidence and limits |
| --- | --- | --- |
| 1 · Bounded recovery | 93, 95, 102, 104, 105 | [Independent QA](../qa/web-network-lab-independent.md) exercised the 64-node limit, invalid graphs, hooks, budgets, interrupted claims and isolated journals. [G4](web-network-lab.md) confirmed the corrected offline engine test. Studio reload requires the same live lab, reconnection and a fresh grant. |
| 2 · Peer handoff | 96–101, 106, 108 | [QA](../qa/web-network-lab-independent.md) recovered the original offer after reply loss and checked peer expiry, rerouting, pause and stale claims. [Security](../qa/web-network-lab-security.md) checked tenant separation with identical UUIDs. The partner and scheduler are simulated. |
| 3 · Governed execution | 94, 103, 107, 109 | [G4](web-network-lab.md) observed three approved frames for each release-two topic and zero visible frames on a held job. [Security](../qa/web-network-lab-security.md) verified denial and content filtering. [Qualification](../qa/web-network-lab.md) records Connect receipts, branch approval and correlated evaluation exports. |
| 4 · Studio and rollback | 110, 111 | [Independent QA](../qa/web-network-lab-independent.md) checked keyboard, recovery, both themes, narrow widths and simulated zoom in Chrome. The accepted job retained release two after rollback and its branch used release one. |
| 5 · Failure and load | 112 and cross-phase checks | [Qualification](../qa/web-network-lab.md) separates the earlier 48-job release-one probe from the repeatable 16-job integrity test. [QA](../qa/web-network-lab-independent.md) also rejected altered histories. These observations establish no production capacity. |

## Scope and readiness

The diff adds the lab, tests, local check commands and supporting records. No SDK manifest, direct implementation, extension or dependency changes appeared. The [guide](../../apps/maple-web/NETWORK-LAB.md) explains role access, storage lifetime and recovery. The [changelog](../../CHANGELOG.md) lists this work under Unreleased.

G4 and both G5 rechecks cover `06a32b1d`. All recorded findings closed. I checked the subsequent diff through `89ffb8a5` and found only documentation and screenshot evidence. The working tree was clean before this report. The range check returned

```text
$ git diff --check 3167c3c8..89ffb8a5 && echo "Diff check clean"
Diff check clean
```

This audit relies on the cited runs for test, lint, build and type evidence. The root baseline reported seven skips. Final changes received scoped Web verification. Broader browser coverage, manual assistive technology testing and production qualification remain outside this approval. The Release Manager retains the G6 checklist and final tree check.
