# Agent Harness review · 151–165

Scope starts after 736656e6. [Acceptance brief](../briefs/harness-151-165.md) and [verification](../qa/harness-151-165.md).

- G4 returned the nested mutable input finding to development. The regression reproduced a negative quote after validation. Commit 6f1c9bc0 freezes both container levels before validation. The reviewer reran the mutation probe and confirmed the saved quotes stayed intact.
- G4 also flagged a timing race in the new recovery test. The test now waits for enabled controls and queued state. Reinspection passed and the full browser scenario passed.
- G5 security found an uncharged turn when receipt persistence failed. Commit 87f7bce8 reserves quota after durable claim before dispatch. The reviewer confirmed the fix and passed the disposable lab boundary. No dependencies added. The security reviewer reported npm audit clean and pip-audit unavailable.
- G5 QA independently exercised failure responses, refresh, retained drafts and role separation. The final scoped run includes the new mutation and quota regressions.

No outstanding blocking findings for the synthetic local lab. No production isolation, live model or general shell assurance.
