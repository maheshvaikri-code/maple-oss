# MAPLE enterprise risk register

First review December 23, 2026. Proposed next review January 6, 2027 or
before promotion, whichever comes first. Role assignments and impact ratings
are engineering proposals. No accepted risks or exceptions.

| ID | Exposure | Potential impact | Control and evidence needed | Owner |
| --- | --- | --- | --- | --- |
| E1 | A revoked peer retains an active transport session | High | Exercise emergency disconnect, certificate replacement and policy reload | Security operations |
| E2 | A participant reads sensitive data in a shared workspace | High | Separate trust domains, inventory existing grants and review workspace membership | Data owner |
| E3 | An administrator can change local records or omit denied actions | High | Independently retained audit records, restricted access and loss alerts | Security operations |
| E4 | Shared infrastructure failure invalidates local recovery assumptions | High | Independent-host recovery exercise with externally verified fencing and receipt reconciliation | Site reliability |
| E5 | Revocation leaves a checkpoint with no authorized writer | High | Define a reviewed transfer or reconciliation procedure before offboarding | Workflow owner |
