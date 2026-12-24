# Enterprise recovery evidence · Class L

Continue the [state continuity plan](../plans/state-continuity.md).
Operators need a read-only comparison before resuming a restored workspace.

- R1. Capture one consistent snapshot of workspace grants, runs, tasks,
  events, definitions, capacity, mail, coordination history and succession
  rules. Include current login availability for granted principals.
  No schema, grant or record changes. Reject unauthorized readers.
- R2. Compare with an independently retained, externally pinned manifest.
  Detect missing, extra and same-count changed data. Reject malformed,
  mismatched or untrusted evidence. Never report payloads or individual IDs.
- R3. Exercise a matching cold restore, then a stale restore containing a
  revoked grant and lacking a later reply and ownership change. Verify
  differences without starting workers. Run the installed operator command.
- R4. Preserve the existing Agent, durable workflow, mailbox and application
  contracts. No dependencies, public releases, external storage writes,
  automatic repair, failover or deferred full-rate soak.
