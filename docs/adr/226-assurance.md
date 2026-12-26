# ADR 226 · Verify recovery at the application boundary

Use the existing socket-only PostgreSQL labs with fresh synthetic authorities. Keep writer exclusion, WAL identity, replay and one-time authorization mandatory. Compare offline file evidence before startup and MAPLE logical evidence before reopening workers. Backups taken during a quiescent window cover only receipts through that cutoff. No inference about later admissions is valid without an independent receipt ledger.

Measure elapsed time with perf_counter_ns through application verification, including synchronous replacement for failover. Report loss as acknowledged receipt count in the observed window. No inference of a zero-time production RPO. Measure the rolling worker deployment on a compatible installed schema separately from migration. Overlap old and new processes, then reverse, probing the data plane and registry. Continuous service claims apply only to measured requests.

Run bounded scenarios sequentially. Accept only complete typed facts from checked drills. The orchestrator is local diagnostics with no ability to promote a caller-selected database. Keep raw evidence private, emit a redacted aggregate and never use a report as authorization to promote.
