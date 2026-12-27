# 238 • Single-authority pool reconciliation

Accepted for private trials. Queue, placement and attempt history share one local private SQLite transaction. Competing scheduler processes use expiring leadership and compare-and-swap. Issue a bounded wave only after commit. A successor treats unfinished work as lost. Work is pure and repeatable because a disconnected executor may finish after takeover. No irreversible effects.

Studio aggregate telemetry cannot authorize execution. Keep a dedicated file per exercise separate from the incident journal. Reusing run_pool would register database-connected workers requiring remote credentials. A new service with distributed consensus adds a separate deployment and failure domain. Reopen for independent coordinator hosts or real handlers.

G1 security co-sign for trusted local OS account, stable clock, dedicated storage and fixed disposable children only. No secrets, workload content, shell input, network listener or production database. Bind each channel to its configured host, validate results independently. Stop on storage failure or fencing conflict. Preserve state for inspection. A lost disk halts scheduling. No security exceptions.
