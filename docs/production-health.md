# Monitor registered workflows

Run one check per exact workspace and version from the private host. Use a
dedicated graph observer granted through `tools._production_gate.grant_observer`,
the host's existing `MAPLE_PG_*` configuration and a trusted owner-only 0600
manifest. Operators and approvers can also read health. Submitter-only and
worker-only logins receive the existing release summary without run counts.

```sh
python -m tools.production_health --manifest pins.json invoice@r1
```

A supervisor can poll every minute, avoid overlapping checks and label the
result by its configured target and sample time. The command emits one JSON
object with `active`, `workers`, `health` and `alerts` when available. Exit 0
means no alarms, 1 means one or more alarms and 2 means unknown health or
invalid usage. Treat missing output or a missed check as unknown. A paused
or staged version can have healthy workers. Check `active` separately before
expecting admission. Polling never submits work, approves a request or
replays an effect.

## Respond to alerts

| Code | First action |
| --- | --- |
| HEALTH_UNKNOWN | Hold promotion. Check the manifest pin, login grant, PostgreSQL connectivity and SQL upgrade. Never fill absent counts with zeros. |
| NO_LIVE_WORKER | Check the worker supervisor, exact capability grant and registration renewal. Restore an authorized worker if the version must serve or drain. |
| QUEUE_STALLED | A ready run has waited at least 300 seconds since its last transition. Check throughput, worker capacity and blocked dependencies before admitting more work. |
| LEASE_EXPIRED | Check the worker and current intent. Allow fenced recovery of pure work. Sweep expired outstanding effects into reconciliation. |
| APPROVAL_WAITING | Route pending run requests to an independent reviewer. Review the current request and policy before deciding. |
| RUN_FAILED | Inspect protected run history, isolate the cause and hold the next stage. A retained failure keeps this alarm active. |
| RECONCILIATION_REQUIRED | Fence the affected operation. Compare the external receipt with the durable intent and resolve with an evidence reference. Never retry an unknown effect automatically. |

Route expected approvals to reviewers and deduplicate persistent alarms.
Escalate loss of service or uncertain effects to the on-call operator.
Preserve the incident timeline and verify recovery across successive polls.

## Interpret the snapshot

Counts are current retained runs for one workspace and capability. They
are gauges, so a historical failure can outlive a rollout. `queued` counts
ready runs. `oldest_seconds` uses the most recent event of each ready run,
rounded down and zero for an empty queue. `running` and `expired` split leased
runs at the database clock. `waiting` counts runs awaiting approval,
`uncertain` counts runs needing reconciliation, and `completed` and `failed`
count those terminal states. Resolved runs leave the uncertain count.
The worker count measures unexpired registrations with matching grants.
Neither registration nor these counts prove end-to-end application success.

The check aggregates retained rows and looks up the latest event only for
ready runs. Budget polling frequency for local history volume. The owner
can rerun the production installation during a maintenance window to update
the SQL and index. Reapply existing dedicated Studio release grants via
`Database.grant` for access to the new login check. Refresh trusted recovery
evidence on the fenced source after upgrading. A previous client can keep
reading the release summary. Older authorities lack health and return an
unknown monitoring result until upgraded.
