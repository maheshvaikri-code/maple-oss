# Studio operations

Open **Operations** in a Studio operator session to investigate runtime problems. The page uses the workspace and tenant already bound to the server. Directory administrator processes have no monitoring route. Reads do not acknowledge policy decisions, rerun workflows, dispatch agents or grant permissions.

## Follow an incident

1. Check source status first. A missing source means its measurements are unknown. A zero means the corresponding query completed and returned zero.
2. Compare the affected workspace's queued and running jobs with active leases. An active registration does not prove that a worker can execute a particular task. Check the workflow version, required capabilities and scheduled time before intervening.
3. Open a trace and compare producer, event identifier, timestamp, parent and result. Check for missing or ambiguous parents before assigning a cause. A trace shows the evidence producers supplied. It cannot prove the order of events across unsynchronized clocks.
4. Review the recommended action. Escalation stays in Studio. Use your approved incident channel for on-call notifications. For runs awaiting approval or reconciliation, use the existing decision procedure and verify receipts before considering any replay.
5. Refresh after correcting the cause. Check the source returned and the incident resolved. Never infer recovery from a missing observation.

## Data boundaries

~~~mermaid
flowchart LR
  Browser[Authenticated operator] --> Studio[Studio loopback server]
  Studio --> Monitor[Workspace monitor]
  Monitor --> Runtime[(PostgreSQL workflow reporting)]
  Monitor --> Policy[(Tenant policy reporting)]
  Monitor --> Observe[(Optional private Observe ledger)]
  Monitor --> Incidents[Process-local incident state]
  Incidents --> Browser
~~~

The workflow totals cover the workspace, including retained terminal runs. The policy counts cover retained decisions for the tenant. Their time windows differ. A policy allowance is not a successful workflow completion.

Observe is optional. Each event identifies its tenant and producer. The event contract has no workspace field. Use a separate ledger per workspace and send only pseudonymous metadata. Never mix workspaces in one attached ledger. Trace labels are supplied by producers and should contain no prompts, personal data, credentials or tool arguments.

The Observe window covers the last 15 minutes by event timestamp. Token usage sums prompt and completion counts. Missing usage or pricing stays unknown. Capacity measures ledger row slots. Estimate time to capacity by dividing remaining slots by the event rate over the window. Late arrivals, future timestamps, bursts and pruning can all change the estimate. Filesystem free space and provider quotas are separate limits.

## Try it locally

Start the [five-profile lab](studio-resilience.md#run-the-five-profile-lab) with `python -m tests.studio_lab --native`. Sign in as **author** and open **Operations**. Select **Errors only** and expand **supplier-screening-01**. Follow the connector error to its model parent and the workflow root. The fixture inserts 12 events once. The initial window contains 6,120 tokens and $0.00756 of synthetic usage. After 15 minutes those events age out. Press Enter in the private lab terminal to stop.

![Operations with a synthetic procurement workspace](qa/studio-operations.png)

For an existing isolated Studio operator, append both arguments to the usual launch command, substituting the path and exact workspace already configured.

~~~sh
--observe-ledger "$PRIVATE_DIR/observe.db" --observe-workspace procurement
~~~

Use a trusted, owner-only directory and a regular owner-only ledger file (0600). Never supply these options during enrollment. Omitting both leaves Observe disconnected. Only attach tenant reporting and ledger data if **every** operator with read access to this Studio instance may see it. The workspace argument confirms the operator's choice. It cannot detect a ledger from another workspace within the same tenant.

## Sampling and recovery

~~~mermaid
sequenceDiagram
    actor Operator
    participant Studio
    participant Monitor
    participant Sources
    Operator->>Studio: Open Operations or refresh
    Studio->>Studio: Check session and configured privileges
    Studio->>Monitor: Sample pinned scope
    Monitor->>Sources: Start eligible reads concurrently
    opt Recognized transient failure within retry budget
        Monitor->>Sources: Retry affected read once
    end
    Sources-->>Monitor: Measurements or gaps
    Monitor->>Monitor: Update incidents from available evidence
    Monitor-->>Studio: Bounded summary and trace details
    Studio-->>Operator: Show sample time and next actions
~~~

The foreground view requests updates every 30 seconds while idle. An unsent policy draft survives these updates. Background tabs, dialogs and busy periods can delay them. Studio needs its initial snapshot, authentication and configured operator privilege checks. A failure of those prerequisites can block the entire view. When refresh fails, check the timestamp and retry before acting on a previous sample.

Once authorized, a sample waits up to three seconds for concurrent sources. Slow reads can continue but each source has at most one outstanding task. A recognized transient error early in the budget allows one retry after 25–50 ms. Repeated failures delay new attempts by 5, 10, 20, 40 and then 60 seconds. Refresh respects that delay.

A queued workload without active registrations, required reconciliation or a full ledger raises an immediate critical incident. Other warnings, including 80% occupancy, escalate when observed again after 60 seconds. The process retains 20 recent resolutions. Restarting Studio resets this history. An incident can resolve when errors leave the window even if the underlying problem persists. Pruning inside the window marks counts partial and prevents a zero error count from clearing prior errors. Confirm recovery independently.

Trace details cover up to 20 recent traces and 40 spans each. Filtering applies to that selection. [Trace detail](qa/studio-operations-trace.png) and [narrow view](qa/studio-operations-mobile.png) show the synthetic lab. See [verification](qa/studio-operations.md) and [outage exercise](qa/studio-operations-site.md) for measured limits.
