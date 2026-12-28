# MAPLE Connect

[Qualify the three local handlers](connect-qualification.md) in fresh processes using synthetic fixtures.

Use a host-controlled catalog to give an agent a narrow set of operations. The SDK includes three local data connectors, [17 messaging connectors](connect-phase2.md), [25 developer and DevOps connectors](connect-phase3.md), [50 data and cloud connectors](connect-phase4.md), [50 business readers](connect-phase5.md), [50 workplace readers](connect-phase6.md) and a gateway for discovering approved MCP tools. The number of available operations depends on the host’s grants and connected services.

[Architecture and sequence diagrams](adr/202-connect.md) · [Implementation](../maple/connect) · [Tests](../tests/connect)

## Manage connectors

[Phase 9](connect-phase9.md) covers regional workers, database promotion checks, the interactive console, signed identities, tenant usage estimates and reviewed connector releases.

[Phase 8](connect-phase8.md) adds a shared registry, versioned access rules, admission leases, a Vault resolver and an offline administration dashboard. Use PostgreSQL across workers or SQLite on a single machine.

[Phase 7](connect-phase7.md) covers access changes, credential lifetimes, circuit recovery and MAPLE Observe. Search every packaged contract with `python -m maple.connect inventory`. Install operations through ConnectorManager to apply the new controls. The local demo below uses the original Gateway.

## Try it locally

From a checkout with MAPLE’s Python requirements installed, run these commands in a POSIX shell. The first command creates a fresh private workspace with three synthetic snapshots.

```sh
work=$(mktemp -d)
python -m maple.connect init "$work/desk"
python -m maple.connect catalog "$work/desk"
python -m maple.connect catalog "$work/desk" inventory
python -m maple.connect call "$work/desk" inventory.lookup A1
python -m maple.connect history "$work/desk"
```

The CLI is a single-user operator example bound to the demo principal. Keep its directory private. It cannot select an arbitrary actor, import plugins or connect to external services. Use the Python API to configure a different policy.

| Operation | Snapshot | Required structure |
|---|---|---|
| catalog.lookup | catalog.csv | UTF-8 header with id and name |
| records.lookup | records.json | Array of objects with string id |
| inventory.lookup | inventory.sqlite | Standalone items table with text id and name, integer quantity |

Each operation accepts one exact string id and returns a matching row or JSON null. Each file is limited to 1 MiB. Supply trusted, static snapshots without symlinks or pending database journals. A grant permits any ID in that snapshot. Use separate directories and gateways for different data owners. Treat returned text as untrusted data.

## Write a connector

Provide an Operation with a trusted description, a tuple of field names and a synchronous handler. By default every call needs an affirmative host decision. This example grants an explicitly prompt-free formatting operation. Run it in a private temporary directory.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import Gateway, Operation, SQLiteAudit

def format_label(arguments, secret):
    return {"label": arguments["name"].upper()}

with TemporaryDirectory() as directory:
    audit = SQLiteAudit(Path(directory) / "events.sqlite")
    label = Operation("labels.format", "Format a label", ("name",), format_label, approval=False)
    gateway = Gateway([label], [("demo", "agent", label.name)], audit=audit)
    registry = gateway.registry("demo", "agent")
    assert registry.execute("labels.format", {"name": "bolt"}).unwrap() == {"label": "BOLT"}
    assert not gateway.search("demo", "other")
```

- Call search with a tenant, actor and optional case-insensitive query. Results are metadata copies. Keep the original operations, handlers, resolver and callbacks inside trusted host code.
- Call registry with the authenticated tenant and actor for a fresh Core ToolRegistry. Keep registries private to that principal. Replace old registries when changing policy. An already issued registry retains its grants.
- Use call with tenant, actor, operation name and a dictionary. All fields are required, each value is a nonempty string up to 1,024 characters. No extra fields. The result must fit in 64 KiB of JSON. No automatic retries. Core may reject inputs or cancellation before the gateway runs.
- Names have two dot-separated lowercase identifiers, each starting with a letter and containing up to 64 lowercase letters, digits or underscores. Field names follow the same identifier rule. Avoid self and cancellation. Use opaque tenant and actor IDs, never email addresses, secrets or customer content.
- Supply an approve callback accepting tenant, actor, operation name and a detached copy of the arguments. Only literal True authorizes the call. Core approval policy can impose an additional decision. Display only reviewed data in any confirmation surface.

## Credentials and audit

Set an operation’s credential to a logical alias such as service. Supply an EnvironmentSecrets instance as the gateway’s resolve argument, using an explicit mapping such as {("demo", "service"): "MAPLE_DEMO_SERVICE"}. The resolver reads the current process environment on each authorized call. Rotation requires updating the process environment or replacing the process. A trusted host may supply a synchronous external resolver with the same tenant and alias signature. No credential is needed for the included data connectors.

The handler receives the resolved value as its second argument. Never echo it, transform it into output or log it. Exact secret matches in serialized results are rejected. This safeguard cannot contain a malicious plugin or detect every derived value. Install only reviewed code. The host supplies handler deadlines, isolation and lifecycle management.

SQLiteAudit requires a dedicated file in a private directory. On POSIX it requires owner-only file permissions. Every request reaching the gateway with valid identifiers gets a start record before authorization. A terminal event follows with success, denied, invalid or failed. The journal records request IDs, actor, tenant, operation name, event and time. Even unknown operation names may be stored. Inputs and results are excluded. The operator controls audit access. The journal is local and mutable by the host.

Use recent with a tenant and a limit of 1 to 500. Custom audit sinks accept five positional strings in order — tenant, actor, operation, event and request ID. Persist synchronously and return None. Raise on failure. An audit_unavailable failure can occur before execution or after a handler ran. Reconcile missing outcomes before considering a retry. No automatic retry is safe for arbitrary operations.

Use a host-managed ephemeral workspace. The local operator retires the snapshots, journal and terminal captures at trial end or within 24 hours, whichever comes first. No background cleanup runs. See the [v1 dataset inventory](adr/202-connect.md#data-contract-and-inventory-v1).

## MCP discovery

For a trusted local MCP service, pass a LoopbackClient constructed with its integer port to discover. The other arguments are a namespace and a mapping from allowed remote names to operator-written descriptions. For example, discover("inventory", client, {"read": "Read inventory"}) binds inventory.read when advertised. Explicitly grant the operation and provide per-call approval. Keep the raw transport host-only. The [loopback protocol test](../tests/connect/test_mcp.py) runs discovery, denial, approved invocation and malformed response checks without an external server.

The bundled client uses HTTP on 127.0.0.1 at /mcp and negotiates protocol 2025-06-18 with a fresh session per operation. A socket timeout of three seconds applies to individual blocking operations. Use a trusted local service. There is no remote identity verification or total transaction deadline. The profile accepts one JSON page, up to 128 tools, up to 32 required string fields per tool and text-only result blocks. It rejects pagination, redirects and streams. The Web HTTPS policy desk has a different session and TLS profile. Connecting it requires a compatible host transport.

## Failure handling

| Code | Meaning |
|---|---|
| invalid | Check operation definitions, identifiers, field names and values. |
| denied | No matching grant or the host withheld approval. |
| failed | Lookup, credential resolution or result validation failed. |
| audit_unavailable | Check journal identity, permissions, availability and outcome before retrying. |
| mcp_error | Raw discovery or transport failed. Check the server profile. |
| local_error | A direct snapshot read failed. Check layout, size and duplicate IDs. |

The CLI writes JSON on success. It returns 2 for usage errors, 3 for policy or validation errors and 4 for workspace failures. Private identifiers, secrets and customer content do not belong on the command line.

## WhatsApp and Telegram

The messaging phase includes **WhatsApp Business Cloud API** and **Telegram Bot API**. Each connector supplies one explicit outbound operation. The CLI demo keeps its three read-only data operations. Construct messaging operations in a trusted Python host. No polling, webhooks, group discovery, attachments, templates, bulk dispatch or automatic replies are included.

| Operation | Operator configuration | Agent inputs |
|---|---|---|
| whatsapp.send | Sender phone number ID, supported Graph version, allowed international numbers in digits, token alias | recipient, text |
| telegram.send | Allowed numeric chat IDs, token alias for the chosen bot | recipient, text |

### Inspect the catalog without sending

This example uses synthetic identifiers, a temporary journal and no token resolver. The host refuses the request. The Graph version illustrates the format only. For an authorized integration, select a version supported by your account.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import ConnectError, Gateway, SQLiteAudit, telegram, whatsapp

operations = [
    whatsapp("123456789012345", "v23.0", ["15550100123"]),
    telegram(["123456789"]),
]
with TemporaryDirectory() as directory:
    gateway = Gateway(
        operations,
        [("demo", "operator", op.name) for op in operations],
        audit=SQLiteAudit(Path(directory) / "audit.sqlite"),
        approve=lambda *_: False,
    )
    assert [op.name for op in gateway.search("demo", "operator")] == [
        "telegram.send", "whatsapp.send"
    ]
    try:
        gateway.call("demo", "operator", "telegram.send",
                     {"recipient": "123456789", "text": "Synthetic example"})
    except ConnectError as error:
        assert error.code == "denied"
    else:
        raise AssertionError("Expected refusal")
```

### Operating boundary

Use a separate gateway for each tenant and sender. Register only the intended operations. A grant applies to **every** recipient allowed by that operation. Use separate registries and gateway configurations for actors with different recipient lists. Keep raw handlers out of agent code. The default credential aliases are whatsapp and telegram. Bind each alias to the corresponding tenant’s token through the host resolver. Never pass a token as a tool argument. Disable HTTP debug output and redact request paths in host tracing because the Telegram API embeds the bot credential in the path.

Before approving, show the operator the authenticated tenant, sender, destination and complete plain text. Require a new decision for each request and verify applicable provider consent and messaging restrictions. Free-form WhatsApp text cannot replace a required template. A Telegram group ID can address multiple people. The operator must know the audience. Approving a request can expose its content to the provider. No live account was used in this preview.

```mermaid
sequenceDiagram
    actor Operator
    participant Agent
    participant Connect
    participant Provider
    Agent->>Connect: Request recipient and text
    Connect->>Connect: Record start and check grant
    Connect->>Operator: Review exact request
    alt Denied
        Connect-->>Agent: Refusal without a send
    else Approved
        Connect->>Connect: Resolve token and validate recipient
        Connect->>Provider: Single HTTPS POST
        Provider-->>Connect: API response
        Connect-->>Agent: Acceptance receipt or bounded error
    end
```

Plain text is limited to 1,024 characters. A successful result contains status accepted and a message_id. It cannot establish delivery or a read receipt. A timeout, malformed reply or missing terminal audit event can occur after a provider accepted a message. **Do not retry automatically.** Check the sender’s records before making any new request. The audit journal omits message content, recipients, tokens and provider response bodies. The host controls any separate reconciliation record.

See [Meta’s text message request](https://www.postman.com/meta/whatsapp-business-platform/request/8gvd47s/send-text-message) and [Telegram’s sendMessage method](https://core.telegram.org/bots/api#sendmessage). The [offline tests](../tests/connect/test_messaging.py) use simulated provider responses.
