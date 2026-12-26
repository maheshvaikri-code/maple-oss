# G5 privacy review · enterprise operations

**Pass for private synthetic trials only.** Reviewed `5bea4cd..8701628`, isolation fix `965a1e8` and the local operator guide. No production personal data or external export approved.

The recorder limits events to generated request and trace IDs, component, status and timing. Metrics omit IDs. Boundary quotas retain configured tenant labels in clear text and deterministic, linkable actor digests. Use synthetic opaque labels and a dedicated recorder per tenant. Observe adds tenant and producer metadata.

**Isolation finding closed.** Trace inheritance now requires the same Boundary instance. A local nested request probe and attempted cross-tenant recorder reuse produced

```text
nested tenants share trace: False
parent trace restored: True
recorder tenant mismatch
```

History and JSONL rotation cap volume. Quota usage clears on a subsequent transaction after rollover. Idle files can persist indefinitely. Before real data use, define purpose, access, residency and expiry for each store and verify deletion across quotas, logs, reports, Observe, traces and backups.
