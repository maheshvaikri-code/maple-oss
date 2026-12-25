# MAPLE Connect Phase 7 · connector management

Use `ConnectorManager` to install operations, restrict each actor to specific resources, rotate credentials and observe results. One manager governs one tenant within a trusted Python process. Give an authenticated agent a scoped registry. Keep the manager, credentials, policy methods and raw handlers on the host.

This is an opt-in private preview. The existing Gateway API remains available. Phase 7 adds controls for [the 195 existing integrations](connect-phase6.md). A registry built outside the manager does not inherit its controls. Replace previous registries during adoption.

## Inspect supported contracts offline

```sh
python -m maple.connect inventory
python -m maple.connect inventory messaging
python -m maple.connect inventory stripe
```

Search by provider, title, family or category with a case-insensitive substring of up to 128 characters. The CLI returns JSON, an empty array for no match, or exit status 3 on an invalid query. No probe runs. Use the SDK for exact matches.

```python
from maple.connect import business_reader, compatibility, connector_inventory

rows = connector_inventory()
assert len(rows) == 195
assert sum(row["family"] == "messaging" for row in rows) == 17
op = business_reader("stripe", {"release": ("prod_1",)})
assert compatibility(op) == "compatible"
assert connector_inventory("stripe.read")[0]["qualification"] == "synthetic"
```

Compatibility checks the declared name, ordered fields, approval flag and credential requirement. It cannot authenticate handler provenance or establish provider permissions. Install only reviewed factories. A matching contract has synthetic evidence. Unknown operations require explicit `allow_custom=True` and remain unqualified. A known operation with an incompatible declaration is rejected even with custom operations enabled.

## Run a managed example

Use a private POSIX directory for MAPLE Observe. This example exercises a local connector, one allowed ID, a refused ID, a policy change and immediate revocation of an old registry.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import ConnectorManager, Limits, ObserveSink, SQLiteAudit, local_operations
from maple.observe import Ledger

with TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "catalog.csv").write_text("id,name\n7,Widget\n8,Gear\n")
    journal = SQLiteAudit(root / "audit.sqlite")
    ledger = Ledger(root / "events.sqlite", ObserveSink.identifier("lab"))
    manager = ConnectorManager("lab", audit=journal, observe=ObserveSink(ledger))
    catalog = next(op for op in local_operations(root) if op.name == "catalog.lookup")
    manager.install(catalog, {"buyer": {"id": ["7"]}}, limits=Limits(calls=10))
    registry = manager.registry("buyer")
    assert registry.execute(catalog.name, {"id": "7"}).unwrap()["name"] == "Widget"
    assert registry.execute(catalog.name, {"id": "8"}).is_err()
    manager.set_access(catalog.name, {"buyer": {"id": ["8"]}})
    assert registry.execute(catalog.name, {"id": "7"}).is_err()
    assert manager.call("buyer", catalog.name, {"id": "8"})["name"] == "Gear"
    manager.set_enabled(catalog.name, False)
    assert not manager.search("buyer")
    report = manager.report()
    assert report["operations"][0]["health"]["successes"] == 2
    assert len(ledger.read()) == 4
    assert len(journal.recent("lab")) == 8
    manager.remove(catalog.name)
```

### Access policy

Each installation takes a mapping from exact actor ID to field restrictions. Every operation field called `resource`, `recipient` or `id` requires an explicit list of permitted values. Other fields may also be restricted. All restrictions must match. An empty actor mapping grants nobody. An empty restriction mapping for an operation with no required selectors permits any otherwise valid arguments for that actor. Use only intended resource aliases. The connector factory checks its configured mapping separately.

| Operation type | Example grant | Additional controls |
|---|---|---|
| Metadata reader | `{"analyst": {"resource": ["release"]}}` | Bind the account, parent resource and target in the host. |
| Messaging | `{"dispatcher": {"recipient": ["123"]}}` | Confirm the exact recipient and message per call before resolving credentials. |
| Local snapshot | `{"buyer": {"id": ["7"]}}` | Use a dedicated immutable snapshot in a trusted directory. |

The host supplies a synchronous `approve(tenant, actor, operation, arguments)` callback for operations requiring confirmation. Only literal True permits dispatch. Reject unrecognized targets. Display the actual account and destination. Preserve direct user approval for any external action. Managed local snapshot readers retain their existing approval-free contract. No external action is authorized by this guide.

Install up to 1,024 operations with 1,024 actors each. A field accepts 1–256 printable exact strings up to 1,024 characters each. Replacing grants or changing enabled state invalidates prior registry handles for that operation, even after re-enabling. Other bindings stay usable. Rebuild registries after changes. A handler that already passed its final policy check can complete. Use `set_access(name, {})` to revoke all grants. A racing policy update may return `conflict`. Read the current policy from your trusted configuration before reapplying.

## Rotate a credential and renew OAuth

```python
from maple.connect import CredentialStore, OAuthToken

store = CredentialStore(clock=lambda: 100, skew=30)
store.rotate("lab", "desk", "synthetic-static")
assert store.status("lab", "desk")["kind"] == "static"

def exchange(tenant, alias, refresh_token):
    assert (tenant, alias, refresh_token) == ("lab", "desk", "synthetic-refresh")
    return OAuthToken("synthetic-new", "synthetic-rotated", 500)

store.oauth("lab", "desk", OAuthToken("synthetic-old", "synthetic-refresh", 115), exchange)
assert store("lab", "desk") == "synthetic-new"
assert store.status("lab", "desk")["expires_at"] == 500
store.revoke("lab", "desk")
assert store.status("lab", "desk")["kind"] == "missing"
```

Pass the store as `resolve=store` to ConnectorManager. The lookup key is the manager tenant and the operation’s configured credential alias. Static rotation takes effect at the next resolution. The host obtains the initial authorized pair and supplies the provider-specific exchange, deadlines and durable secret custody. The library makes no authorization requests itself. Never log, serialize or pass token objects to agents.

The store holds up to 1,024 bindings in memory. Expiry is absolute Unix time in seconds. At or inside the default 30-second margin, one caller runs the synchronous exchange and followers wait up to five seconds. A replacement inside the margin is retained for renewal but denied for immediate use. Exceptions or malformed exchanges remove the affected binding to avoid replay. Recover and reinstall through the host. Concurrent rotation or revocation supersedes a pending renewal. Removing a token locally cannot invalidate previously issued credentials at the provider. The store accepts up to 16,384 printable characters, subject to each connector’s tighter restrictions.

## Dispatch and failure behavior

```mermaid
flowchart LR
    A[Authenticated actor] --> R[Scoped registry]
    R --> M[Manager and revision]
    M --> J[Required SQLite audit]
    M --> P[Grant and field policy]
    P --> H[Host approval]
    H --> G[Admission and circuit]
    G --> C[Credential resolution]
    C --> V[Final revision check]
    V --> O[One connector attempt]
    O --> J
    J --> T[Optional local Observe]
```

```mermaid
sequenceDiagram
    participant Agent
    participant Manager
    participant Host
    participant Guard
    participant Connector
    Agent->>Manager: Operation and arguments
    Manager->>Host: Record start
    Manager->>Manager: Validate grant, fields and revision
    Manager->>Host: Confirm if required
    Manager->>Guard: Request admission after recheck
    alt Capacity blocked
        Guard-->>Manager: Timed or concurrency refusal
    else Admitted
        Manager->>Host: Resolve or renew if required
        Manager->>Manager: Check revision before dispatch
        Manager->>Connector: Invoke once if still authorized
        Connector-->>Manager: Result or error
        Manager->>Guard: Settle ticket
    end
    Manager->>Host: Record terminal event and emit optional telemetry
    Manager-->>Agent: Checked result or content-free error
```

| Signal | Interpretation and operator action |
|---|---|
| invalid or denied | Check arguments, grant, current revision, resource and approval. Rebuild stale registries. |
| rate_limited | Default sliding window is 60 admissions per 60 seconds per binding, shared by actors. Inspect retry_after in seconds. |
| busy | Eight admitted calls by default. Wait for capacity. No queue or automatic replay. |
| circuit_open | Three consecutive admitted failures open the circuit for 30 seconds by default. A single subsequent call may probe recovery. |
| failed | Resolution, handler, projection or result validation may have failed. Inspect credentials and audit before considering another call. |
| audit_unavailable | Start failure prevents dispatch. After an attempt, the outcome may be indeterminate. Reconcile before taking further action. |

The manager reports passive health only. A closed circuit starts with unknown health. Success gives healthy, a failure gives degraded, an open circuit gives unavailable and an eligible recovery probe gives recovering. Inspect enabled separately. A cancelled admission still consumes rate budget. Disabling or replacing access preserves guard state. Removing and reinstalling resets it. Install a new binding to change limits. Supply bounded callbacks and transport deadlines. No background traffic, cluster-wide quotas or automatic retries.

## Evidence and operations

Use `manager.report()` for installed contracts, policy revisions, aggregate actor counts, limits, guard snapshots, error counters and the last 256 control changes. Keep this report host-side. It excludes access lists, arguments, tokens and payloads. A successful handler and a missing terminal audit can coexist. Check audit_failures independently of health.

The required [audit journal](adr/202-connect.md) records capacity refusals as denied. The optional Observe sink records precise outcomes in the event ID prefix. Join its trace ID to the journal request ID. Tool events carry pseudonymous tenant and actor IDs, elapsed milliseconds and the built-in operation name or custom. Use `ObserveSink.identifier(tenant)` for ledger ownership. Long or reserved IDs are mapped into the Observe namespace. Observe errors increase observe_failures without changing the connector result. Some malformed or cancelled Core calls never reach Connect.

Keep one manager per tenant and process. Restore policies from trusted host configuration on restart. Counters and credentials are process-local. Use private operator-controlled storage for audit and telemetry. Retire the synthetic workspace at trial completion or within 24 hours, whichever comes first. Review credential, retention, identity and distributed enforcement requirements before any production trial.

## Repeat the concurrent trial

From the checkout on POSIX, run the following with MAPLE’s dependencies installed. The trial creates temporary local audit and Observe databases and synthetic credentials. It does not require accounts.

```sh
PYTHONPATH="$PWD" python tests/connect/management_trial.py
python -m pytest -q -o addopts= tests/connect
```

The trial checks that 200 calls from 16 threads generate one renewal, 100 successes, 50 policy denials and 50 rate-limit refusals. Every Observe trace must match a start and terminal audit event. Treat this as a correctness check. It does not measure production throughput.

Use a fast, nonblocking monotonic clock for capacity controls. A throwing, nonfinite or backward reading fails closed with a generic error. If the failure occurs while opening a circuit, the full cooldown starts at the next valid reading. The OAuth clock uses Unix seconds instead.
