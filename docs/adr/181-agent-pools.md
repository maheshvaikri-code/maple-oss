# ADR 181 · One pool per process and security principal

Use trusted threads around DurableWorker. A process per task would discard
warm registrations. A shared remote scheduler would introduce another
authority. Keep PostgreSQL as the sole lease, registration and task ledger.
One supervisor owns entry and withdrawal via ExitStack. Start polling
only after all registrations succeed. Each slot polls synchronously until
stop. Finish admitted polls and handlers before withdrawal. A worker fault
sets the shared stop event and propagates after draining. No automatic
replay. The process supervisor owns restarts after reconciliation.

CISO boundary is a single trusted handler set with one database identity.
Use separate processes and OS isolation across trust boundaries. Head of
Data retains the existing ledger and retention rules. No additional payload
storage. Capacity above the per-process cap is unqualified. A handler that
never returns can prevent drain. Use external deadlines and fencing.
