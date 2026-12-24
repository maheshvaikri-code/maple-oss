# Enterprise state continuity delivery plan

[Brief](../briefs/state-continuity.md) · [ADR-176](../adr/176-state-continuity.md)

| Work | First deliverable | Exit evidence for enterprise use |
| --- | --- | --- |
| 1. Conversation continuity | SC1, restartable ordered turns | Bound growth, concurrent edits, sensitive-data redaction and history export |
| 2. Agent memory | SC1, versioned workspace facts | Confirm isolation, provenance, classification and forgetting policy for each memory class |
| 3. Durable messaging | SC2, direct PostgreSQL requests and replies | Restart, ambiguous commit, conflicting key, quotas, expiry and backpressure |
| 4. Assignment recovery | SC3, preauthorized recovery after grant removal | Verify races, unavailable successor and reconciliation of external effects |
| 5. Availability | Extend existing readiness drills to independent machines | Fence former writer, partition, restore, reconcile all receipts and measure recovery and loss |
| 6. Identity lifecycle | Exercise rotation and removal of active principals | Revocation bounds across database, broker and workers, audited privileged changes |
| 7. Audit integrity | Export administrative and workflow events to independently protected storage | Detect missing, changed and reordered records, restrict readers and test delivery alarms |
| 8. Retention and disaster recovery | Inventory all stores and apply holds before archive selection | Restore an archive, reconcile and verify backup expiry before approved deletion |

## Initial parallel packages

- SC1 maple/durable/context.py, tests/durable/test_shared_context.py,
  docs/shared-context.md. SharedContext(coordination, name) uses existing
  versioned Coordination. append(turn_id, role, text, expected=...), read(),
  remember(key, value, expected=...), recall(key). No SQL changes.
- SC2 maple/durable/exchange.py, tests/durable/test_exchange.py,
  docs/durable-exchange.md. install_exchange(db) after db.install().
  Exchange(db, workspace).submit(key, recipient, payload), pending(),
  reply(request_id, value), status(request_id). Stable request_id string.
- SC3 maple/durable/succession.py, tests/durable/test_succession.py,
  docs/succession.md. install_succession(db) after install_coordination(db).
  configure_successor(owner_db, workspace, key, previous, successor)
  binds current assignment. Succession(db, workspace).recover() returns
  recovered keys on the next authorized scan. No new long-running daemon.
- SC4 tests/durable/test_state_continuity.py. Combine modules after reviewing
  their interfaces. Use real PostgreSQL, isolated socket-only lab, regression
  suite and independent verification. Roll back by pausing submissions and
  preserving data. Do not resume a durable request on an ephemeral backend.

Keep the first three packages independent. Use fresh schemas in test labs.
Do not alter existing installers. No production rollout until operator-owned
prerequisites are satisfied. The full-rate soak remains deferred.

## Enterprise follow-through

| Owner | Decision or check before expanding the preview | Failure response |
| --- | --- | --- |
| Site reliability | Record cluster identity, timeline, last independently observed receipt and policy revision before promoting a replacement | Keep the replacement fenced if any accepted receipt or permission change is missing |
| Identity operations | Test certificate rotation with active connections and compare all restored database grants and rules against an independent inventory | Disable affected access and reconcile through the designated owner |
| Security operations | Exercise denied writes, privileged rule changes and missing audit events against an independently administered destination | Alert on sequence gaps and quarantine incomplete evidence |
| Data owner | Apply archive policy to transcript versions, facts, ownership events, rule versions, requests, replies and their backup copies | Preserve held records and block deletion until restore and reconciliation succeed |

The [read-only comparison](../restore-evidence.md) now detects differences
between a cold copy and a separately retained, pinned source snapshot.
See the [drill](../qa/restore-evidence.md) and [risk register](../risk/register.md).
A snapshot cannot identify a receipt that the source never recorded.

The [enterprise checks](../enterprise-reconciliation.md) now exercise
independent client and grant evidence, audit ranges, archive holds, active
session removal and local failover. An old backup matched its original pin
but failed current client and grant checks.

For site qualification, measure loss and recovery time on independently
fenced hosts, validate every broker and pool, exercise the protected audit
destination under interruption and apply the approved retention schedule
to each store. Keep manual review of discrepancies before dispatch.

The [site kit](../site-qualification.md) includes a Mac observer preflight,
two Linux roles and a worker handoff drill. The [archive](../audit-archive.md)
handles validated audit batches on a protected POSIX filesystem. The
data owner still supplies retention decisions, independent pins, continuous
observation, external backups and any authorized deletion process.
