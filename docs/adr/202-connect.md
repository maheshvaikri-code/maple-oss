# 202 · Host-owned connector gateway

Keep connector registration entirely in trusted Python. One Gateway per host holds immutable operations, exact per-tenant actor grants, a just-in-time resolver and a host confirmation callback. No grants by default. Validate bounded string inputs before asking. Every MCP operation requires independent approval, even when read-only. Create fresh Core registries bound to one principal. Keep policy checks inside handlers. Avoid exposing credentials or untrusted remote descriptions as catalog metadata. Use SQLite for local audit with no payloads. Record start before handler execution and terminal outcome after it. A missing outcome is indeterminate and never automatically retried. No worker isolation or distributed audit claim.

## Alternatives and trust

The Core registry is deliberately general. Mutating a shared registry per request risks exposing another principal’s definitions. Instead, give each principal a fresh registry. The operation catalog and policy store stay host-side. Core may reject malformed input or cancelled calls before entering Connect. Only calls reaching the gateway have a Connect audit trail.

Avoid dynamic imports, raw plugin paths and arbitrary endpoints in agent inputs. A node can supply the existing MCP client via a trusted adapter. The built-in transport is a narrow JSON loopback profile with session management. Operators pin the names and descriptions they want to publish. MCP read-only annotations alone cannot grant access.

Use a local append-only API backed by short SQLite transactions. A database administrator can still modify records. The host protects the private directory, associates opaque IDs with identities and controls retention. Keep secrets in a host resolver, with no credential management endpoint. No identity claims from model output. Actor grants do not implement row-level filtering. Partition data sources by trust domain.

```mermaid
flowchart LR
    Operator -->|Operations and grants| Gateway
    Agent -->|Scoped definitions| Registry[Core ToolRegistry]
    Registry --> Gateway
    Gateway -->|Request ID and outcome| Audit[(SQLite)]
    Gateway -->|Alias after consent| Resolver[Host resolver]
    Gateway --> Files[CSV and JSON snapshots]
    Gateway --> Inventory[(Read-only SQLite)]
    Gateway --> MCP[Local MCP service]
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Host
    participant Audit
    participant Tool
    Agent->>Gateway: Invoke granted operation
    Gateway->>Gateway: Validate identity and operation syntax
    Gateway->>Audit: Persist start before execution
    Gateway->>Gateway: Check exact grant and fields
    opt Approval required
        Gateway->>Host: Request decision for this input
        Host-->>Gateway: Allow or deny
    end
    alt Refused
        Gateway->>Audit: Record refusal
        Gateway-->>Agent: Bounded error
    else Permitted
        opt Credential required
            Gateway->>Host: Resolve tenant alias
        end
        Gateway->>Tool: Invoke once
        Tool-->>Gateway: JSON result
        Gateway->>Audit: Record outcome
        Gateway-->>Agent: Checked result or error
    end
```

Rollback by withdrawing the scoped registry and restarting the host without Connect. Preserve audit storage. No Core schema changes or background services.

## Data contract and inventory v1

Review on 2027-01-25 or before accepting any non-synthetic data. The local operator owns access, retention and deletion of this private workspace. For this trial, expire the workspace at the end of the trial or 24 hours after creation, whichever comes first. Use a host-managed ephemeral directory with that lifetime. The library has no background deletion process. Close consumers, verify the directory belongs to this trial, and retire it through the host storage lifecycle. Do not store copies outside that boundary.

| Dataset | Location under workspace | Producer | Consumers | Deletion owner | Expiry |
|---|---|---|---|---|---|
| Catalog v1 | catalog.csv | CLI init | catalog.lookup | Local operator | Trial end or 24 h |
| Records v1 | records.json | CLI init | records.lookup | Local operator | Trial end or 24 h |
| Inventory v1 | inventory.sqlite | CLI init | inventory.lookup | Local operator | Trial end or 24 h |
| Journal v1 | audit.sqlite and SQLite sidecars | Gateway via SQLiteAudit | Host recent and CLI history | Local operator | Trial end or 24 h |

Snapshot contracts are specified in [the operator guide](../connect.md). The journal uses SQLite application ID 0x4d504c43 and user version 1. It initializes only an empty, unversioned database. A nonempty unversioned file or incompatible version fails closed. Keep previous files separate when rolling back. Each connect_events row has an integer sequence key, UTC created_at, tenant, actor, operation, UUID request_id, event and terminal flag. A start can have at most one matching success, invalid, denied or failed outcome. The host controls all identifiers except requested operation names. Even a syntactically valid unknown operation name is recorded. Never embed personal data in identifiers. No payloads, approval arguments, credential aliases or results belong in the journal. The CLI displays query results on stdout, so keep terminal capture inside the same data boundary.
