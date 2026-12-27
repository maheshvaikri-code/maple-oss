# Phase 22 retrospective • 27 December 2026

## Facts

G0–G5 covered design, implementation, scoped physical recovery, local regression and independent review. The first full test run missed retry starvation. A reviewer reproduced it before acceptance. No external deployment took place.

## Keep

Preserve the separate database authority, worker binding and reviewer identity checks. Keep real process loss and stale settlement assertions alongside concurrency tests. Use complementary environments for optional driver coverage and label overlapping counts.

## Why the third worker stayed idle

The attempt budget expired before a healthy worker ran. Selection revisited the first host after the second failed. The algorithm removed only the previous host and took the first remaining entry. Original examples checked a change of host but never required progress across three candidates. The plan described a different host without specifying traversal under repeated failures. The new PostgreSQL regression in tests/durable/test_studio_lifecycle.py requires three distinct placements for this stable roster and checks later distribution. It makes no fairness guarantee under changing availability.

## Evidence gap

A preflight source digest could not identify the exact running snapshot. The physical trial ran during development from a mutable checkout while authority changes continued. The plan isolated site resources but did not require an immutable artifact. The final local replay cannot close that physical evidence gap.

| Follow-up | Target | Status |
|---|---|---|
| Require bounded retry traversal across three compatible hosts | Durable lifecycle test | Implemented in 1ef30ec and feb77e6 |
| Archive the tested commit, record controller and harness digests, and execute only the archive in the next physical trial | Next site qualification checklist | Proposed, no doctrine edit |
| Preserve separate evidence for controller failure, gateway loss and writer recovery | Next recovery brief | Proposed, no production test authorized |
