# Distributed Studio operations

Phase 19 adds browser-independent reporting to the [Control Center](studio-control.md). Use a private workstation and synthetic records. A local coordinator accepts reports from independent clusters, keeps the scoped incident journal and supplies separate delivery workers. The operator controls transport and supervision.

~~~mermaid
flowchart LR
    R[(Reporting databases)] --> C[Read-only collector]
    C -->|Aggregate frames over pinned pipe| I[Bound receiver]
    I --> J[(Fleet journal)]
    J --> S[Managed Studio]
    J --> Q[(Scoped delivery queue)]
    S -->|Two-person retry decision| Q
    Q --> H[Private HTTPS sink]
    J --> B[Witnessed snapshot]
    B --> F[(Fresh recovery journal)]
~~~

## Access and operation

Run `python -m tools.studio_fleet --help` in the checkout with the existing durable Studio dependencies. Use Python 3.12 and a private POSIX directory with mode 0700. Never expose Studio through a proxy. Keep the fleet journal, delivery queue and all SQLite sidecars on the same trusted local host. Only the aggregate stream crosses the reporting boundary.

1. Give the collector a separate reporting environment. Point MAPLE_REPORT_USER and MAPLE_PG_DATABASE at the policy reporting login and database. Configure MAPLE_PG_SOCKET or the existing verified TLS settings. Supply MAPLE_RUNTIME_USER, MAPLE_RUNTIME_DATABASE and MAPLE_RUNTIME_SOCKET or the corresponding verified runtime TLS settings. Do not supply a policy writer or a managed browser profile. Use a dedicated optional ledger with both Observe arguments as in the [Operations guide](studio-operations.md).
2. At the coordinator, use the same tenant, workspace, exact rule map and managed directory path as the Control Center operators. The path is part of the journal binding. The reporting host needs none of these local files.
3. Use one supervised collector and one bound receiving process per cluster. Start with a finite run. The following shows a local rehearsal with a managed local directory. For other directory modes use the same directory flag as Studio.

~~~sh
set -o pipefail
python -m tools.studio_fleet collect --tenant northstar --workspace procurement \
  --cluster east --interval 1 --limit 2 |
python -m tools.studio_fleet receive --tenant northstar --workspace procurement \
  --cluster east --directory "$PROFILE" --control-journal "$JOURNAL" \
  --control-rules "$RULES"
~~~

For ongoing collection omit the limit and use a 30-second interval. For separate hosts have a supervisor launch the remote collector over a pinned noninteractive SSH channel. Pipe its stdout directly to the local receiver. Authenticate the machine before trusting its readings. Never forward an agent, accept an unknown host key, multiplex untrusted writers or use a public socket. Frame labels provide scope checks only. A compromised reporting host can falsify its own readings.

Each LF-terminated JSON frame is at most 4,096 bytes. It contains the binding, sample timestamp, source states, selected runtime counts, policy availability and optional aggregate Observe usage and capacity. It excludes traces and provider payloads. Clocks must agree. Future, stale, replayed or misbound observations stop ingestion. Investigate a repeated clock or wrong channel before restarting. A closed channel stops progress. Inspect the last sample age and monitor supervisor exits independently.

The collector uses MAPLE_REPORT_PASSWORD if supplied and ignores MAPLE_PG_USER and MAPLE_PG_PASSWORD. It verifies both PostgreSQL roles at startup and in each read-only transaction. Use the existing scoped reporting grants from [the lab](../tests/studio_lab.py). Membership in another role, elevated PostgreSQL flags, schema creation, write privileges or function execution in the monitored schema can prevent collection. Missing privileges and connectivity failures can surface as unavailable sources. Check the reporting roles independently when a source stays down.

Start the existing managed Studio operator process with the Phase 18 flags and add `--background-reports` to consume imported observations without overwriting them on a browser refresh. Studio still checks the session, operator privileges and initial snapshot. This flag does not launch a collector. Stop a collector with SIGTERM or SIGINT and close the pipe. Use a supervisor with its own process deadline for blocked I/O. The receiver exits on EOF.

## Deliver and recover notifications

Run a separate dispatcher per receiver. The private preview accepts an explicitly trusted TLS certificate for 127.0.0.1, a port and one of two formats. It cannot target an arbitrary hostname or follow redirects. Use a dedicated CA or a self-signed certificate containing the loopback IP in its subject alternative name. Keep the credential and listener outside Studio. The operator is responsible for keeping the receiver isolated.

~~~sh
python -m tools.studio_fleet dispatch --tenant northstar --workspace procurement \
  --directory "$PROFILE" --control-journal "$JOURNAL" --control-rules "$RULES" \
  --delivery-queue "$QUEUE" --receiver-port "$PORT" --receiver-ca "$CA" \
  --receiver-format webhook --limit 2
~~~

Omit the limit for continuous polling. Allow one dispatcher per queue. Use a different queue file for each receiver. Supply the same four delivery arguments to the managed Studio command to enable **Notification delivery**. The server configures the receiver. Browser input cannot choose it. The dispatcher processes notifications across the roster. An operator can review retries only for their local cluster.

| Format | Private route | JSON |
| --- | --- | --- |
| webhook | POST /events | Notification ID, cluster, timestamp, code and status |
| chat | POST /chat | ID and text containing the cluster, code and status |

Both use the notification ID as the Idempotency-Key header. A 2xx response records acceptance. Connection errors, 408, 425, 429 and server errors permit another attempt after one and then two seconds. Other non-success responses quarantine the entry immediately. Each cycle permits up to three attempts. A crashed worker leaves a claim for up to 30 seconds. An ambiguous send can reach the receiver more than once. Deduplicate by ID before any downstream action.

The journal retains 200 notifications. The first dispatcher poll imports the retained snapshot only. Later polls require continuity. Each queue holds up to 1,000 unsent entries, including quarantine, and 200 recent decisions. If ingestion stops, inspect dispatcher exit status, clock, storage, receiver health and notification IDs. Use `--drain` only to send previously queued work without importing more. A history gap needs reconciliation against receiver receipts before a new queue can be initialized. Never assume an empty queue accounts for events already rolled out of the journal.

### Rehearse a failed delivery

Run `python -m tests.studio_lab --native` as described in the [Control Center guide](studio-control.md). The lab seeds a single permanent rejection using an in-process receiver. Open the author and reviewer profiles separately. No notification leaves this lab.

1. As author, inspect the local cluster, incident code and notification ID. Check receiver receipts before choosing **Request retry** and confirming.
2. Refresh as the reviewer and choose **Approve retry** or **Reject retry** within five minutes. The requester cannot decide. A rejected or expired request leaves the item in quarantine.
3. Refresh to verify that the item is queued after approval. The lab has no running dispatcher. In a configured installation the dispatcher handles the next attempt. Approval never retries the underlying agent or workflow.

~~~mermaid
sequenceDiagram
    participant Q as Delivery queue
    participant H as Local HTTPS sink
    actor A as Author
    actor R as Reviewer
    Q->>H: Send with stable ID
    H-->>Q: Permanent refusal
    Q->>Q: Quarantine
    A->>Q: Request one retry cycle
    R->>Q: Confirm current request
    alt Approved by a different member
        Q->>H: Resend with original ID
    else Rejected or expired
        Q->>Q: Hold for reconciliation
    end
~~~

[Desktop delivery](qa/studio-distributed.png) · [Reviewer on mobile](qa/studio-distributed-mobile.png)

## Snapshot and disaster recovery

Provide fresh paths in trusted owner-only directories on local POSIX storage. Backup uses a consistent SQLite snapshot, a 128 MiB limit and a ten-second SQLite progress budget. Hard-link support is required for exclusive publication. The command prints a SHA-256 witness. Retain it independently of the file. The witness alone does not authenticate an untrusted source.

~~~sh
python -m tools.studio_fleet backup --tenant northstar --workspace procurement \
  --directory "$PROFILE" --control-rules "$RULES" --control-journal "$JOURNAL" \
  --target "$COPY"

python -m tools.studio_fleet restore --tenant northstar --workspace procurement \
  --directory "$PROFILE" --control-rules "$RULES" --backup "$COPY" \
  --witness "$WITNESS" --target "$RESTORED"
~~~

Stop ingestion, delivery and operator processes before cutover. Restore with the original tenant, workspace, directory type, canonical directory path and rules. Restore needs the directory profile but can run without the original journal. Validate the restored cluster scope, latest observations, open incidents and notification IDs before switching. History after the snapshot may be lost. Resume sampling to check whether any retained incident still applies.

Restoration clears pending reminder approvals and active pauses. It does not copy the separate delivery database. Queue binding includes the journal path, device and inode, the fleet configuration, receiver format, port and certificate digest. Keep the old journal and queue isolated. Never reuse the old queue for a replacement journal. Reconcile all pending and ambiguous deliveries against the receiver before enabling a fresh queue. A new queue can retransmit the retained outbox. Require fresh approvals for outstanding remediation. Store database backups, operator profiles, receiver logs, witnesses and exported data under separate retention controls.

[Qualification evidence](qa/studio-distributed.md) · [Three-host trial](qa/studio-distributed-site.md) · [Withdrawal](releases/studio-distributed.md)
