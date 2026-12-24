# MAPLE enterprise risk register

First review December 23, 2026. Proposed next review January 6, 2027 or
before promotion, whichever comes first. Role assignments and impact ratings
are engineering proposals. No accepted risks or exceptions.

| ID | Exposure | Potential impact | Control and evidence needed | Owner |
| --- | --- | --- | --- | --- |
| E1 | A revoked peer retains an active transport session | High | [Local reload](../qa/enterprise-rotation.md) left an existing session active. Prove termination at every broker and pool before resuming | Security operations |
| E2 | A participant reads sensitive data in a shared workspace | High | Separate trust domains, inventory existing grants and review workspace membership | Data owner |
| E3 | An administrator can change local records or omit denied actions | High | [Verify complete intervals](../audit.md) and test restricted storage, denied actions and gap alerts through the site collector | Security operations |
| E4 | Shared infrastructure failure invalidates local recovery assumptions | High | Independent-host recovery exercise with externally verified fencing and receipt reconciliation | Site reliability |
| E5 | Revocation leaves a checkpoint with no authorized writer | High | Define a reviewed transfer or reconciliation procedure before offboarding | Workflow owner |
| E6 | Recycled login names inherit a previous identity's retained messages or rules | High | Never reuse names and verify the identity inventory after restoration | Identity owner |
| E7 | Snapshot history and unanswered mail grow beyond storage or processing capacity | High | Limit enrollment, monitor capacity and design quotas, holds and expiry before production | Data owner |
| E8 | A shared grant-table lock delays workspace permission changes | High | Measure lock waits, restrict direct SQL access and configure server-side transaction limits | Database operator |
| E9 | A restored backup predates revocation, a reply or a side effect | High | Compare the [pinned reference](../restore-evidence.md) and [independent receipts and grants](../reconcile.md) before dispatch | Recovery lead |
