# MAPLE Connect Phase 8 · shared connector controls

Use this private preview when two or more trusted workers need the same tenant policy, quota and circuit breaker. Each worker runs its own reviewed operations. A PostgreSQL writer coordinates workers across hosts. A private SQLite file is enough to try two processes on one machine. No additional daemon is required. Existing [Phase 7](connect-phase7.md) registries keep their original local behavior.

## Try two workers offline

Run this example in a Python environment with MAPLE installed. All data and handlers are synthetic. The second worker has no executable operation until it explicitly attaches one.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import (
    DistributedConnectorManager, Limits, Operation, SQLiteAudit,
    SQLiteControlStore, render_dashboard,
)

with TemporaryDirectory() as folder:
    root = Path(folder)
    path = root / "controls.db"
    SQLiteControlStore(path).initialize()
    def worker(label):
        return DistributedConnectorManager(
            "demo", SQLiteControlStore(path), audit=SQLiteAudit(root / label),
            approve=lambda *args: True,  # synthetic fixture only
        )
    admin, peer = worker("admin.db"), worker("peer.db")
    op = Operation("lab.read", "Read a fixture", ("resource",),
                   lambda args, secret: {"count": 7})
    grants = {"reader": {"resource": ["queue"]}}
    version = admin.install(op, grants, deployment="demo-1", allow_custom=True,
                            limits=Limits(calls=10, concurrency=2), lease=30)
    assert peer.search("reader") == []
    peer.attach(op, deployment="demo-1", allow_custom=True)
    tools = peer.registry("reader")
    args = {"resource": "queue"}
    assert tools.execute(op.name, args).unwrap() == {"count": 7}
    version = admin.set_enabled(op.name, False, expected=version)
    assert tools.execute(op.name, args).is_err()
    version = admin.set_enabled(op.name, True, expected=version)
    assert tools.execute(op.name, args).is_err()
    assert peer.call("reader", op.name, args) == {"count": 7}
    version = admin.set_access(op.name, {}, expected=version)
    assert peer.search("reader") == []
    assert "lab.read" in render_dashboard(peer.report())
    admin.remove(op.name, expected=version)
```

To inspect a populated snapshot, run the following from the repository or kit using its installed wheel. Choose a new private output path. The trial creates and retires temporary SQLite controls and journals. Open the HTML locally, then discard your copy.

```sh
python tests/connect/distributed_trial.py ./sample.html
```

Search by operation, filter by policy, attachment and health, and expand each row to inspect capacity, failures and retry timing. Tab and Enter operate the controls. Print uses the current selection. The page is a read-only point in time. Regenerate it after changes. It contains no policy editor, actor identifiers, edit tokens or live network connection. The included dashboard is a reproducible four-operation fixture.

## Architecture

```mermaid
flowchart LR
    Host[Trusted administrator] -->|install or edit with expected version| DB[(Single writer)]
    A[Worker A] <-->|policy and admission| DB
    B[Worker B] <-->|policy and admission| DB
    DB -. host replication .-> R[(Standby)]
    A & B -->|per-call lookup| V[Vault KV v2]
    A & B --> J[Local audit and optional Observe]
    B -->|report| H[Offline HTML]
```

The host authenticates tenant and actor, protects admin methods and attests that a deployment label identifies the same code, destination mappings and credential configuration on every worker. Reuse a label only for identical deployments. The database cannot verify handler identity. Keep code, aliases and secret resolution under host control. Attach checks operation name, ordered fields, approval setting, credential alias and deployment. Custom operations require opt-in on every worker.

```mermaid
sequenceDiagram
    participant Agent
    participant Worker
    participant Writer
    participant Host
    Agent->>Worker: Scoped tool call
    Worker->>Writer: Check version and grant
    Worker->>Host: Ask for approval if required
    Worker->>Writer: Recheck and reserve one lease
    Worker->>Host: Resolve credential if required
    Worker->>Writer: Check version and live lease
    alt Current and admitted
        Worker->>Host: Attempt local handler once
    else Stale or revoked
        Worker->>Worker: Refuse execution
    end
    Worker->>Writer: Settle once
    Worker->>Host: Terminal audit and optional Observe
    Worker-->>Agent: Result or bounded error
```

## Operator workflow

1. Initialize a dedicated store once. Use a private local directory with a user-owned file on POSIX. Never share SQLite over a network filesystem. For PostgreSQL use a dedicated trusted schema and a host-supplied factory returning a fresh non-autocommit DB-API connection with positional %s parameters, such as pg8000. Pin its search path, set finite connection and I/O timeouts and verify TLS across hosts. The SDK closes each connection. Limit runtime grants to the control table after setup.
2. Install once. Use opaque IDs for tenant, actors, deployment and selectors. Supply every resource, recipient and id field present. No free-text policy filters or raw email addresses. An empty grant mapping denies everyone. Keep messages and secret values out of identifiers.
3. Attach locally on each worker after startup. Give agents only the authenticated actor's registry. Search returns inert metadata. Replace every older registry during adoption. Existing Gateway and local manager instances are independent.
4. For an edit use the operation's current version from install, attach, report or the previous edit. A conflict requires inspecting the latest policy and deciding again. Pause and access changes invalidate pinned tools even after re-enabling. They preserve quota and circuit history. Remove only after draining. A new installation resets health, grants and limits and needs fresh attachments. The report's aggregate revision is a sum over current installations. It can decrease and cannot authorize edits.
5. Use finite handler and resolver deadlines below the admission lease. A lease lasts 0.001–86400 seconds, default 60. Maximum 4096 starts per window and 256 concurrent leases per operation. An expired admission counts as a failure and a late result is refused. Reports project expiry on detached rows. A newly tripped circuit can display its full cooldown until a worker transaction records expiry. One worker can probe after cooldown. Use synchronized authority clocks. Clock regression fails closed.
6. During an outage pause traffic and reconcile uncertain calls using audit request IDs. A failed initial lookup may raise control_unavailable before a request starts. Failures during dispatch may surface as failed. A missing terminal audit or settlement can follow a successful external action. Never replay automatically. Revocation and lease expiry cannot cancel effects after the final check.
7. For database recovery, stop writes, verify replication and fence the original writer independently. Check WAL and control documents before promotion. Redirect the factory to the sole writable endpoint only after verification. Reconcile unknown effects before resuming. The host owns replication, fencing, promotion and backups. A read-only replica cannot authorize work. No automatic local fallback.

```python
from maple.connect import PostgresControlStore, VaultResolver

def configure(connect_to_writer, token_for_tenant):
    authority = PostgresControlStore(connect_to_writer)
    authority.initialize()
    resolve = VaultResolver(
        "vault.example.invalid:8200",
        {("demo", "billing"): ("kv", "demo/billing", "token")},
        token_for_tenant,
    )
    return authority, resolve
```

Supply the resolver through the manager's resolve argument. The synchronous host callback obtains a fresh Vault token for each mapped lookup. The resolver sends one verified HTTPS GET to a configured [KV v2 read path](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2) using [Vault token authentication](https://developer.hashicorp.com/vault/api-docs). No redirects, retries or cached secrets. A 10-second socket timeout and 1 MiB JSON cap apply. Only a live version with an undeleted printable field is accepted. Token issuance, renewal and least-privilege Vault ACLs remain host responsibilities. The local trial uses an HTTPS fixture, not a live Vault server.

The authority serializes writes within a tenant. It stores up to 1024 operations per tenant, 512 KiB configuration per operation and 1 MiB total per document including admission state. Keep policies small. A report reads the tenant and shows shared health plus local attachment and local audit and Observe failure counts. Journals stay local. No provider probe, fleet log aggregation or throughput guarantee is implied.

[Design and retention](adr/210-connect-distributed.md) · [Private trial evidence](qa/connect-phase8.md) · [Reviews](reviews/connect-phase8.md)
