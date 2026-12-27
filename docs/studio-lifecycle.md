# Phase 22 • Resident agent pools

A pool accepts successive batches while its controller stays online. One MAPLE requester and one MAPLE worker agent share a private broker per logical host. Each worker reuses a local or pinned SSH interpreter. The controller starts sessions on demand and retires failed sessions. PostgreSQL holds the queue, lease, credential generation and administrative history across process restarts.

The [Phase 21 scheduler](studio-scheduler.md) remains available for individual batches. The lifecycle queue has its own schema and controls. A pause on one does not pause the other.

```mermaid
flowchart LR
    A[Author] --> UI[Studio Control Center]
    R[Reviewer] --> UI
    UI -->|Versioned decisions| DB[(Pool authority)]
    Q[Batch submitter] --> DB
    L[Active controller] -->|Renew and claim| DB
    S[Standby controller] -->|Acquire after expiry| DB
    L --> M[Resident MAPLE agents]
    M --> W[Dedicated local or SSH workers]
    W -->|Verified reply| M
    M --> L
```

## Trust boundary

Run on a trusted POSIX host with Python 3.11 or later, the existing MAPLE durable dependencies and a private PostgreSQL database. Use a dedicated restricted database owner and one tenant and workspace per database. Keep the roster, directory and all ancestor paths protected against concurrent changes. Work is limited to repeatable square and double tasks. Host provisioning means starting agent processes on approved capacity. No virtual machine, OS account, cloud resource or boot service is created.

The controller token is an application capability. Never give a worker the database login or controller token. PostgreSQL administration remains a higher privilege. Protect the database, event history, WAL, replicas and backups. Revocation blocks new authority and fences old results. Already admitted computation may finish. It cannot safely undo a nonrepeatable effect.

## Recovery

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as PostgreSQL
    participant W as Worker
    participant S as Standby
    C->>P: Acquire lease and claim a job
    C->>P: Authorize exact reservation
    C->>W: Dispatch work
    S->>P: Request ownership
    P-->>S: Busy while lease is live
    Note over C,P: Controller fails and lease expires
    S->>P: Acquire a new epoch
    P-->>S: Recover eligible abandoned work
    C--xP: Old epoch cannot commit
    S->>P: Claim a new reservation
```

Use the same authority, approved controller credential and execution binding for replacement. A lease cannot fence a second independent database writer. Do not promote a database based on controller expiry. Stop for storage uncertainty, clock regression, mismatched identity or unexpected duplicate execution.

## Worker isolation

Local interpreters inherit the controller's OS identity. For remote workers use the [pinned worker roster](studio-scheduler.md#pinned-workers) and separate non-root accounts with explicit site controls. The worker directory remains immutable. A changed host pin or address requires a separately reconciled pool. The controller checks the binding before provisioning. It permits one initial start and at most two replacements per host per controller lifetime. A restart never silently retries a task. The authority accounts for retry attempts.

## Run a private pool

Use the repository root and an empty, dedicated database. Set MAPLE_PG_USER, MAPLE_PG_DATABASE and MAPLE_PG_SOCKET to the login, database name and absolute private socket filename. See the [TLS settings](studio-scheduler.md#run-one-private-batch) for remote access. Never put a password in the command line.

```sh
lab=$(mktemp -d)
pool() {
  python -m tools.studio_lifecycle --tenant demo --workspace lab "$@"
}
echo '{"hosts":{"east":{"tenant":"demo","skill":"square","slots":1}},"quotas":{"demo":1},"attempts":2}' | pool install --credential "$lab/active"
echo '{"jobs":[{"id":"j1","tenant":"demo","skill":"square","value":7}]}' | pool submit --batch first
pool serve --credential "$lab/active" --seconds 2
pool status
pool stage --credential "$lab/next"
```

Expect one completion and a staged replacement. The temporary directory is for disposable testing only. For continued use keep both files in an owner-only directory under controlled custody. Install and stage create new files exclusively. If a command exits 2, inspect status and the private directory before retrying. A failed database operation may leave an unused file. Never overwrite a live credential.

Use 1–16 hosts with one slot each and 1–3 attempts. The CLI reads at most 64 KiB of JSON per input. Submit 1–256 jobs per batch. An identical replay under the same batch name is safe. Changed content is rejected. After 128 retained batches, reconcile and archive the pool before installing a fresh one in a different database.

For SSH supply the same `--workers` directory at installation and on every controller. Omit `--seconds` for continuous service. A second process with the same credential and binding waits for ownership. The active controller renews its 20-second lease between waves. A slow wave can lose ownership. On SIGINT or SIGTERM the controller stops reserving, drains and releases ownership on clean exit. Monitor process exits separately.

## Manage the pool

Enable `--lifecycle` on both native-directory [Control Center](studio-control.md) launches. Use the pool tenant and workspace and the server-side [MAPLE_SCHEDULER settings](studio-scheduler.md#connect-managed-studio). The scheduler flag is independent. Never send controller credentials to Studio.

1. An author proposes pause, resume, rotation or revocation. A different reviewer approves or rejects the current version within 120 seconds. Refresh after conflicting changes or timeout.
2. Pause blocks new claims and launches. A live controller keeps renewing. Allow running work to settle before planned maintenance.
3. Stage a fresh credential before requesting rotation. Approval fences the previous generation. Start the replacement controllers with the staged file and verify the new generation and live status. Rotation clears revocation and preserves pause. Resume separately if required.
4. Revocation stops controller access. Check for outstanding work and reconcile before recovery. Rotation affects only the application credential. SSH keys and PostgreSQL logins have separate lifecycles.

Studio shows the latest 20 administrative events without member identifiers. Restrict access to the full `maple_lifecycle.events` table, including member identifiers and system or operator actions. Back it up with the ledger. This history depends on database integrity. Never start controllers against a restored copy while another authority could still be active.

See the [qualification results](qa/studio-lifecycle.md) and [site boundaries](qa/studio-lifecycle-site.md).
