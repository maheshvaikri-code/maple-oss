# Operations verification

| Scenario | Required observation |
| --- | --- |
| Source isolation | A private synthetic PostgreSQL workspace, a second workspace and one tenant ledger. Use the reporting logins. Count all scoped rows, distinguish failed sources from zero, never forward a payload. |
| Trace reconstruction | Cross-producer parent, missing parent, ambiguous identity, cycle, partial usage, costs and bounded display. Tenant mismatch must not expose event metadata. |
| Incident lifecycle | Simulate a transient read failure, persistent failure, cooldown, escalation and recovery. Verify read-only behavior, redacted errors and bounded state. |
| Browser behavior | Require a valid operator session. Deny admin projection and forged scope. Use real trace evidence in Chrome. Check keyboard disclosure, error filtering, refresh stability, narrow layout, 200% zoom, both themes, source failure and retry. |
| Capacity | Show forecast assumptions and incomplete coverage. Distinguish slot limits from filesystem free space. |
| Resilience | A controlled client requests monitoring samples while the disposable runtime loses and regains connections. Check policy and Observe remain usable. Remote lanes require explicit scope and capacity checks. |

Use private services. Do not give remote clients credentials, tenant identifiers, ledger contents or production actions. Record work history, release boundaries and rollback under docs.
