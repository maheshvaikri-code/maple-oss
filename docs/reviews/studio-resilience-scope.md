# Phase 16 · G6 entry review

**Pass for checkout-only synthetic use.** Project Reviewer, 26 December 2026. Reviewed `e90ffb1..36a24d7` against the [brief](../briefs/studio-resilience.md), [ADR 234](../adr/234-studio-resilience.md), [implementation plan](../plans/studio-resilience.md) and [verification matrix](../plans/studio-resilience-verification.md). This audit uses filed results. I did not rerun tests.

| Brief | Evidence for acceptance |
| --- | --- |
| 1. Native identity and scale | [Independent QA](../qa/studio-resilience-independent.md) observed one winning concurrent edit, SCIM pagination and dual approval. With 200,000 synthetic audit entries occupying 18,620,416 bytes, assignment, approval, session renewal, denial after revocation and a 200-event view worked. This establishes audit capacity only. [Browser and maintenance runs](../qa/studio-resilience.md) cover existing modes, managed login and provisioning without grants. |
| 2. Fenced promotion | The [drill](../../tools/studio_resilience_drill.py) checks tenant, key identifier and revocation on the source and replaying peer. The [review run](studio-resilience.md) recorded writer fencing, receipt, WAL, history and revoked-session checks around promotion and refusal of reused authorization. This is a disposable pair on one host. |
| 3. Administrator control | [Security review](../qa/studio-resilience-security.md) confirms transaction-bound profile checks and server-side containment limits. Independent QA exercised expiry and denied emergency approval. Chrome testing covered keyboard suspension, audit visibility, two themes, mobile width and zoom. |
| 4. Rotation and evidence | The maintenance trial rejected the old directory key on a live session and verified the archive offline. Independent QA recorded rejection of changed evidence. The [operator guide](../studio-resilience.md) requires separate custody of the witness and historical key. |
| 5. Retention and recovery | The drill checks a stopped copy against a manifest and verifies history before clearing access. Independent QA recorded rejection of wrong and replayed witnesses, absence of the retired alias and denial of prior administrator and session access. The witness covers audit history alone. |

## Completion and limits

The [G4 finding](studio-resilience.md) was closed. The reviewed scale test blob matches the audited revision. No open major findings, blockers or waivers appear in G4 or G5. [Filed regression and static checks](../qa/studio-resilience.md) report 5,825 passed, seven conditional skips and five passed subtests at runtime revision `97fe36a`. The focused run covered subsequent assertions with 106 passes. Later changes through the audited revision were confined to tests and documentation. The asyncio fixture warning remains recorded.

README and the Unreleased changelog point to operator instructions. The [withdrawal procedure](../releases/studio-resilience.md) stops operators before other services, isolates the database and retains evidence. It forbids retired-key reuse and live downgrade. No SDK change or existing-store migration appears in the diff.

The [remote trial](../qa/studio-resilience-site.md) adds synthetic client evidence only. Aroora remained unreachable. Multi-host fencing, site custody, real-data retention approval, provider acceptance, assistive technology, hosted CI and soak remain outside this sign-off. Enterprise merge and promotion require separate decisions. Final commit and clean-tree confirmation belong to the integrating owner.
