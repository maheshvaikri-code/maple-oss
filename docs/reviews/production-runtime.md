# Production runtime review

G4 reviewed registered release admission, service dispatch and managed Studio isolation. G5 identified a high-priority trigger privilege issue. The fix uses caller privileges and checks the exact relation, operation, timing and row level. The unrelated-table regression and normal guarded inserts passed. A second review of the model and connector paths identified a tenant length mismatch and quota semantics. The text profile now validates its SDK tenant constraint. CLI help and the runbook describe reservations and provider billing separately.

The worker trusts host code. A live registration does not attest a binary. Operator and approver identities must remain independent at the site. External effects require provider receipts and reconciliation. The gate covers enrolled registered graphs only. See [verification](../qa/production-runtime.md).
