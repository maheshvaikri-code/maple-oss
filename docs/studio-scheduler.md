# Phase 21 • Distributed scheduling

The private scheduler shares one synthetic batch across controller processes. It uses a dedicated PostgreSQL database for reservations, a control version for Studio decisions and a separate revision for each committed wave. The [Phase 20 local command](studio-orchestration.md) still uses SQLite.

```mermaid
flowchart LR
  A[Managed author] --> C[Studio Control Center]
  R[Separate reviewer] --> C
  C -->|Pause or resume| P[(PostgreSQL writer)]
  S[Scheduler] -->|Lease and reservations| P
  T[Standby controller] -->|Observe and acquire on expiry| P
  P -->|Synchronous WAL in the drill| D[(Standby database)]
  S -->|Check authority before each launch| W[Bound worker channels]
  W -->|Correlated replies| S
```

## Operating assumptions

Use PostgreSQL 17, a dedicated restricted database owner and one tenant, workspace and batch per private database. Only trusted controllers and the managed Studio server may access this login. Keep separate accounts for other functions. Never give a database credential to the remote worker. A database administrator or a compromised controller can override application policy. This preview processes synthetic data only.

Use a private Unix socket or hostname-verified TLS. Keep clocks stable. Replication and independent fencing are operator responsibilities. A missing or unreachable authority stops dispatch. Never launch a second writer to work around a database outage.

## Managed decisions

In Control Center, check Job scheduler counts and revision. An author requests a pause. A different managed reviewer can approve or reject within two minutes. A stale decision is refused. Request and approve resume the same way. Refresh before retrying an uncertain action. Approval opens admission for the next scheduling run. It does not start a process. Already admitted work can finish. A disconnected worker can outlive its controller, so use only repeatable tasks.

## Run the local failover drill

From this checkout with Python 3.11+, MAPLE durable dependencies and PostgreSQL 17 tools on PATH, run `python -m tools.studio_scheduler_drill`. The drill uses two new Unix-only data directories, prints their private parent path and retains them for inspection. It stops both servers. Do not restart the original timeline.

```mermaid
sequenceDiagram
    participant A as First controller
    participant P as Writer
    participant S as Replica
    participant B as Recovery controller
    A->>P: Reserve first task and submit workflow
    P->>S: Stream WAL synchronously
    B->>S: Verify replay through flushed WAL position
    B->>P: Stop disposable writer and verify refusal
    B->>S: Recheck replay and promote
    B->>S: Compare snapshot and original receipt
    B->>S: Acquire after expiry and quarantine lost host
    B->>S: Complete workflow through MAPLE agents
    A--xS: Stale dispatch denied
```

This drill tests physical replication on one machine. The worker failover exercise and database recovery exercise are separate. Production promotion needs independent storage and host fencing.

## Run one private batch

Prepare a fresh, dedicated database. Set MAPLE_PG_USER, MAPLE_PG_DATABASE and MAPLE_PG_SOCKET to the login, database and absolute private socket filename. For verified TLS use MAPLE_PG_HOST, MAPLE_PG_PORT, MAPLE_PG_CA and MAPLE_PG_PASSWORD in place of the socket. Keep secrets out of shell history. Use existing approved access only.

```sh
python -m tools.studio_scheduler install --tenant demo --workspace lab
python -m tools.studio_scheduler run --tenant demo --workspace lab <<'JSON'
{"policy":{"hosts":{"east":{"tenant":"demo","skill":"square","slots":1}},"quotas":{"demo":1},"attempts":1},"jobs":[{"id":"job0","tenant":"demo","skill":"square","value":0},{"id":"job1","tenant":"demo","skill":"square","value":1},{"id":"job2","tenant":"demo","skill":"square","value":2}]}
JSON
python -m tools.studio_scheduler status --tenant demo --workspace lab
```

Expect three completions at revision four. Install creates maple_scheduler.ledger. Status reads aggregate counts and advances the clock and pending expiry. No cleanup or reset command is provided. Keep the original JSON, roster and ledger together. Exit 0 indicates success, 1 means work remains queued or failed, and 2 indicates invalid configuration or a scheduler failure. On uncertain commit inspect the authority before retrying.

Use the Phase 20 [batch format](studio-orchestration.md) up to 65,536 bytes. The distributed CLI binds a single tenant to one database. Each of up to 16 logical hosts takes one slot. MAPLE agents use a private in-process broker and delegate square or double to isolated local interpreters by default. This is real MAPLE handler execution with synthetic tasks. It does not load arbitrary agent code.

For a competing controller use the same input, database, execution mode and roster with `standby` in place of `run`. Start after the first reservation. Standby waits up to 65 one-second intervals for a 60-second lease, and returns without dispatch when no tasks are running. If work was paused before launch, wait for the lease to expire and use `run` after resume. Retry consumes an attempt for uncertain work. Reservations refused by a pause before dispatch return to the queue without a penalty.

## Pinned workers

For previously authorized disposable Linux environments, add `--workers` with an absolute path to an operator-controlled 0700 directory. Keep all three files owner-only (0600), single-link and at most 16 KiB each. Avoid spaces and special characters. Worker selection is independent of the job payload.

- `identity` holds a dedicated noninteractive SSH identity provisioned by the operator.
- `known_hosts` has one verified Ed25519 host key per exact logical alias, such as east. Verify through an independent channel.
- `hosts.json` maps the same aliases to trusted addresses. A loopback example is `{"east":{"user":"worker","address":"127.0.0.1","port":2222}}`.

The controller starts /usr/bin/ssh only when a job is admitted. It disables forwarding and agent use, ignores user configuration, pins the host key by alias and requests one fixed Python 3 program. Use a non-root account with its own OS resource and network controls. The controller sends a nonce, skill and integer, checks the exact nonce and independently recomputes the answer. Any malformed reply, wrong pin, timeout or disconnect fails the task. Each SSH process is scoped to one batch. Never use this launcher on hosts requiring a separate admission wrapper. The shared KVM and aroora require their specific site harness.

## Connect managed Studio

Add `--scheduler` to an existing native-directory [Control Center](studio-control.md) launch for both managed accounts. Use the same tenant and workspace and supply the dedicated server-side connection with MAPLE_SCHEDULER_USER, MAPLE_SCHEDULER_DATABASE and MAPLE_SCHEDULER_SOCKET or the HOST, PORT, CA and PASSWORD equivalents. Existing reporting connections stay separate. Keep the private authority and directory pairing stable. The scheduler stores current control state and pending member information, without a permanent decision history.

## Recovery and custody

The first scheduler lease binds the CLI execution mode and, for SSH, the canonical roster of aliases, user names, IPv4 addresses, ports and pinned host keys. A different roster or missing worker directory cannot take over a remote reservation. Use a separate fresh database for a different exercise. Keep the directory, its ancestors and files under trusted ownership and unchanged throughout both controller lifetimes. OpenSSH reads pins at connection time. Use a distinct verified key and host for each alias. Embedded harnesses must enforce their own channel identity and placement policy.

Protect snapshots, WAL, backups and replicas. Pending Studio member IDs can persist in retained copies after expiry. A new writer needs the exact reservation history, independent confirmation that the previous writer cannot return and a trusted clock. Never promote on lease expiry alone. See [verification](qa/studio-scheduler.md) and [the monitored exercise](qa/studio-scheduler-site.md).
