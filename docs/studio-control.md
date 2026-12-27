# Studio Control Center

Use Control Center to compare explicitly configured clusters in one workspace. Use [Operations](studio-operations.md) to investigate an individual trace. This preview is for private synthetic environments.

## Rehearse a handoff

1. Start the [native five-profile lab](studio-resilience.md#run-the-five-profile-lab) with `python -m tests.studio_lab --native`. Keep the terminal private.
2. Sign in as **author** and open **Control Center**. Check sample age and coverage before comparing the local and peer clusters. The lab records a single peer observation. It will age while the local view refreshes.
3. Select **Request pause** and confirm. This requests a 15-minute pause in repeated warning reminders for the local cluster. The request expires in five minutes.
4. Open the reviewer URL in a separate browser profile, sign in and open **Control Center**. Review the warnings and choose **Approve** or **Reject**, then confirm. Refresh the author view to verify the result. A different managed account must make the decision.
5. Download the notification JSON to inspect the local integration format. Treat the export as workspace data. End both sessions and press Enter in the terminal to stop the disposable lab.

The pause changes reminder delivery only. Alert transitions and critical notifications remain visible. No workflow is restarted, retried or modified. A reviewer decision never authorizes a workload action.

## Configure an isolated fleet

Run one Studio operator instance per local cluster and role using the existing managed directory settings. Use the same directory, workspace, tenant, rule map and journal path across the instances. Supply the local cluster name on the server. Keep the journal in its own owner-only directory (0700) on a local filesystem under the Studio account. Do not share the file over network storage. The operator is responsible for mapping each name to the correct reporting databases. Give each cluster a separate Observe ledger.

Example additions to the existing managed Studio command for the east cluster

~~~sh
--control-journal "$PRIVATE_DIR/fleet.db" --cluster east \
--control-rules '{"east":{"queue":3,"errors":1,"capacity":80,"slo_bp":9990,"sla_bp":9900},"west":{"queue":5,"errors":2,"capacity":90,"slo_bp":9990,"sla_bp":9900}}'
~~~

For west, use the west reporting databases and change only the local cluster selection in these flags. Cluster identifiers use lowercase letters, digits and hyphens, start with a letter and have at most 32 characters. Up to eight clusters can participate. To change the roster or thresholds, coordinate a new journal across all participants. Preserve the old journal as a separate record. New history starts empty.

| Rule | Meaning |
| --- | --- |
| queue | Queue count at which a warning opens |
| errors | Errors in a 15-minute Observe window that trigger a warning |
| capacity | Percentage of retained ledger slots at which a warning opens |
| slo_bp | Internal availability objective in basis points. 9990 means 99.90% |
| sla_bp | Service agreement reference in basis points, at most the internal objective |

## Read the evidence

~~~mermaid
flowchart LR
  A[East operator] --> EA[East Studio]
  B[West operator] --> WB[West Studio]
  EA --> E[(East reporting sources)]
  WB --> W[(West reporting sources)]
  EA --> J[(Private fleet journal)]
  WB --> J
  J --> H[Incident and sample history]
  J --> N[Local notification outbox]
~~~

The availability indicator measures the fraction of observed minutes in which both runtime and policy reporting were available. It measures reporting reachability. An application can fail while its reporting stores are healthy. A failed sign-in, an unavailable privilege check or a closed browser can leave a gap. Missing minutes contribute neither successes nor failures. Always compare coverage. The indicator alone cannot establish contractual compliance.

For the latest 1,440 UTC minute buckets including the current minute, each cluster keeps the last observation per minute. The signed error budget equals the allowed unavailable time at the configured SLO minus the observed unavailable time, assigning one minute to each observed bucket. A negative number shows an overrun. History uses the last observation in each displayed UTC hour. Token and cost values describe rolling 15-minute windows. Never sum adjacent snapshots. No estimate replaces missing usage or pricing.

## Approvals and notifications

~~~mermaid
sequenceDiagram
    actor Author
    participant East as East Studio
    participant Journal
    actor Reviewer
    Author->>East: Confirm warning pause request
    East->>Journal: Record expiring request
    Reviewer->>East: Review through separate managed session
    East->>Journal: Check request, membership and decision
    alt Approved
        Journal->>Journal: Pause reminders for 15 minutes
    else Rejected or expired
        Journal->>Journal: Keep reminders enabled
    end
    Author->>East: Refresh and inspect history
~~~

The local outbox retains the latest 200 notification records. Downstream consumers should deduplicate by notification ID. Download is a snapshot and does not acknowledge delivery. No webhook, messaging account or paging provider is contacted. The latest 200 history records are operational evidence. Keep independent records if a longer audit history is required.

Investigate a stale cluster by checking its operator view, session, reporting connectivity and journal binding. Refresh before repeating an action after a lost response. On configuration or permission failure, restore the original trusted settings. Avoid changing ownership or relaxing permissions on an unverified file.

## Trust and retention

Use a trusted, stable local clock and protected directory ancestors. Studio stores a clock high-water mark to prevent an expired request from reappearing when time moves backward. A clock jump forward can expire history or decisions early. Correct the clock and inspect the journal before continuing. SQLite schema, ownership and row checks catch malformed records. They cannot authenticate a replacement made by someone controlling the same operating-system account. Keep separate accounts for hosts with different trust levels. The roster binding includes the directory type and canonical configuration path. Never repoint a directory profile to another authority under an existing journal.

Only a managed operator with access to the whole roster should be granted this view. All configured peers are visible. Only the local cluster receives samples and decisions from that operator. Read-only members cannot request or approve pauses. Changes to the warning set cancel pending requests and current pauses. Unavailable evidence does not clear a previously observed condition.

The foreground view takes a sample when opened or refreshed. It polls approximately every 30 seconds when visible and idle. A confirmation dialog pauses polling. A sample older than two minutes is labeled stale. The journal retains open incidents across restarts and evaluates timers on activity. There is no unattended collection or delivery while the views are closed. The temporary lab removes all its state when stopped. To exercise restart persistence, use a separate private journal outside that lab as described above.

## Local integration

Download JSON produces a newest-first array of records with an opaque 32-character hexadecimal `id`, server-assigned `cluster`, `at` in Unix milliseconds, incident `code` and `status` (warning, critical, reminder or resolved). Request and approval events stay in incident activity. Treat downloaded files as independent copies with their own retention obligations. A backlog of more than 200 notifications can roll past a slow consumer.

The loopback console uses its existing private session and same-origin checks. The browser sends an empty object to `POST /api/control` for a sample. The only supported commands are `{"op":"request"}`, `{"op":"approve","id":"…"}` and `{"op":"reject","id":"…"}` using the current pending request ID. Commands recheck session authority after sampling. Resubmit only after inspecting activity. Invalid or expired decisions can return 400, denied sessions and roles 403, and unavailable services 503. Never pass credentials, identity or a destination in the JSON.

[Light view](qa/studio-control.png) · [Dark view](qa/studio-control-dark.png) · [Narrow layout](qa/studio-control-mobile.png) · [Validation](qa/studio-control.md) · [Withdrawal](releases/studio-control.md)
