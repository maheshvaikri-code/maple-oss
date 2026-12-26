# MAPLE Connect Phase 9 · enterprise operations

Manage a fleet of trusted workers from one tenant console. Regional routing, role checks, audit history and a private release catalog build on [Phase 8](connect-phase8.md). All features are opt-in. The preview uses synthetic data and existing Python dependencies. Signed identities require the existing security extra with PyJWT. Cross-host coordination requires a single writable PostgreSQL endpoint.

## Run the console locally

From a checkout or extracted kit with MAPLE and its security extra installed, run one command at a time. The trial also needs OpenSSL.

```sh
python tests/connect/operations_trial.py operator
python tests/connect/operations_trial.py auditor
python tests/connect/operations_trial.py viewer
```

Each invocation starts a separate five-minute fixture and prints its HTTPS address, ephemeral public-key pin and role. Stop it early with Ctrl+C. Each process has six synthetic operations, two regional managers, a disposable certificate and its own private SQLite file. All local clients receive the chosen role. Use only a private machine without forwarding. There is no external login, provider request or real tenant. The fixture key and data expire with the trial.

To view it with Chrome on macOS, copy the address and pin into the prompts in a second terminal. The temporary profile accepts the specific test key. The resolver rule confines this profile to loopback. Do not change your regular browser trust settings.

```sh
printf 'Demo address > '
read -r address
printf 'Demo public-key pin > '
read -r pin
profile=$(mktemp -d)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir="$profile" --disable-background-networking --disable-sync \
  --no-first-run --disable-extensions \
  --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1" \
  --ignore-certificate-errors-spki-list="$pin" "$address"
```

Close the disposable profile and discard it after the trial. In the operator view, search for billing, choose Pause, cancel and confirm the policy is unchanged. Repeat and confirm. The refreshed row shows Paused and a new revision. Resume uses the same confirmation flow. Use the auditor view to inspect cost estimates and page through correlated starts and outcomes. Separate demo launches reset data. A shared deployment uses a common store.

| Role | Health and region priority | Pause and resume | Usage and events |
|---|---|---|---|
| Viewer | Yes | No | No |
| Operator | Yes | Yes | No |
| Auditor | Yes | No | Yes |

## Deployment boundaries

```mermaid
flowchart LR
    SSO[Host SSO session] -->|private token| UI[HTTPS operations console]
    UI --> F[Pinned issuers and tenant grants]
    UI -->|versioned changes| DB[(Single PostgreSQL writer)]
    Host[Host application] --> R[Regional router]
    C[Reviewed release catalog] --> A[Regional manager A]
    C --> B[Regional manager B]
    R -->|one selection| A & B
    A & B --> DB
    A & B --> J[Operations journal]
    J --> DB
    UI --> J
    DB -. replication .-> S[(Standby)]
    H[Host failover coordinator] -->|gated promotion| S
```

The regional router invokes host-provided manager objects. The example runs both locally. For remote execution the host must supply trusted local handlers that target the named region over its authenticated transport. The router provides neither RPC nor a health monitoring daemon. A health probe must be bounded, side-effect-free and return a boolean. Exceptions skip a region. Invalid responses fail closed. A policy change during selection causes conflict. After selection, a denial, timeout or handler error never causes a second dispatch. A drain takes effect on future selections. Calls past the final policy read can finish.

## Install and route reviewed connectors

This example uses the private catalog as a connector SDK. Provide a trusted Operation, a numeric major.minor.patch release and an opaque deployment label unique to the reviewed implementation. Catalog search returns detached manifests. No version range, remote plugin download or implicit latest. Only host code can install, attach or change policy. Custom releases require explicit consent. Preserve matching deployment labels and code across nodes.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import (
    ConnectorCatalog, ConnectorRelease, DistributedConnectorManager,
    Operation, OperationsJournal, RegionalRouter, SQLiteControlStore,
)

with TemporaryDirectory() as folder:
    store = SQLiteControlStore(Path(folder) / "lab.db")
    store.initialize()
    journal = OperationsJournal(store)
    journal.initialize()
    op = Operation("queue.read", "Synthetic queue", ("resource",),
                   lambda args, secret: {"depth": 7}, approval=False)
    catalog = ConnectorCatalog([
        ConnectorRelease(op, "1.0.0", "queue-build-1", allow_custom=True)
    ])
    assert catalog.search("queue")[0]["version"] == "1.0.0"
    workers = {
        region: DistributedConnectorManager(
            "demo", store, audit=journal.sink(region, {op.name: 1250})
        ) for region in ("east", "west")
    }
    grants = {"reader": {"resource": ["sample"]}}
    catalog.install(workers["east"], op.name, "1.0.0", grants)
    catalog.attach(workers["west"], op.name, "1.0.0")
    healthy = {"east": False, "west": True}
    router = RegionalRouter("demo", store, workers, healthy.__getitem__)
    version = router.configure(["east", "west"])
    assert router.call("reader", op.name, {"resource": "sample"}) == {"depth": 7}
    assert journal.report("demo")["cost_micros"] == 1250
    assert journal.events("demo")[0]["region"] == "west"
    router.configure([], expected=version)
    assert router.report()["order"] == []
```

Use one store object for the managers, router, journal and console within each host. A second process can construct its own store object targeting the same writer. The worker map must include the configured region IDs. Initial configuration requires no expected version. Subsequent changes require the latest version. An empty list drains all regions. Only host administrators have access to configure. Reserve admin.pause and admin.resume for the console. Do not expose raw managers or handlers to agents.

## Federate identities

Mount OperationsConsole at the root of a dedicated HTTPS origin behind trusted session middleware. The middleware obtains an access token from the user's authenticated session and sets the private WSGI environment key maple.token on every request. Never forward a browser identity header into this key. The host owns identity-provider sign-in, logout, revocation, key rotation, session expiry and secure cookies. Use one console process per session or sticky routing because each process creates a CSRF secret.

```python
from maple.connect import Federation, OperationsConsole

def create_console(manager, router, journal, rsa_public_key):
    issuer = "https://id.example.invalid"
    identities = Federation(
        "maple-operations",
        {(issuer, "current"): rsa_public_key},
        {(issuer, "subject-7", "demo"): ("operator-7", "operator")},
    )
    return OperationsConsole(manager, router, journal, identities,
                             origin="https://console.example.invalid")
```

Provide cryptography RSA public key objects of at least 2048 bits. Pin keys separately for each issuer and key ID. Accept only signed RS256 tokens with exactly alg, kid and typ=at+jwt headers. Required claims are iss, sub, aud, tenant, iat, nbf and exp. Use a single exact audience, integer seconds with iat ≤ nbf < exp, and at most 900 seconds from issuance to expiry. The token size limit is 16 KiB. Authorization uses the host's (issuer, subject, tenant) mapping. Client role claims have no authority. See [PyJWT validation](https://pyjwt.readthedocs.io/en/stable/api.html) and [JWT deployment guidance](https://www.rfc-editor.org/rfc/rfc8725.html).

```mermaid
sequenceDiagram
    participant Browser
    participant Host
    participant Console
    participant Store
    Browser->>Host: Request snapshot through session
    Host->>Console: Supply private signed access token
    Console->>Console: Verify key, issuer, audience, time and tenant role
    Console->>Store: Read health, routes and permitted audit data
    Console-->>Browser: Role-specific snapshot
    Browser->>Browser: Review and confirm pause or resume
    Browser->>Console: POST change via host session
    Console->>Console: Recheck token, origin, operator and CSRF
    Console->>Store: Journal start, compare version, record outcome
    Console-->>Browser: Refresh or reconcile
```

The console serves GET /, GET /snapshot, auditor GET /events?after=0 and operator POST /change. Submit exactly operation, enabled and expected as JSON within 2048 bytes. Send the snapshot CSRF value as X-Maple-CSRF. Operator requests require a matching Origin. Stale changes return 409. Authorization errors return 403. On 503 or a lost response, inspect the current version and journal before deciding what to do. A failed terminal audit can leave an applied change with an incomplete record. Use TLS termination with strict request framing, deadlines and access logs that omit credentials.

## Accounting and recovery

OperationsJournal.initialize creates maple_connect_journal. Serialize writes per tenant on the same authority. Keep direct database writes restricted. Events carry tenant-local IDs, region, operation, opaque actor and request IDs, event and database timestamp. The first start fixes the integer USD micro-unit price. Each success costs that price once. Unpriced calls, administrative events and failures cost zero. For example, 1250 micros represents USD 0.001250. A repeated identical event has no additional effect. Conflicting terminals are refused. Missing terminals remain incomplete. Invalid calls count as failed. The report includes administrative actions in the counts. The events method takes an exclusive after cursor and a limit of 1–500, default 100. Aggregate reports scan tenant history. They estimate connector usage, independent of provider invoices and token metering.

For failover, quiesce traffic and capture the required WAL position, controls and journal receipts. The host acquires exclusive incident ownership across processes and restarts. Construct FailoverCoordinator with an opaque target ID and bounded callbacks named identify, fenced, is_primary, replayed, documents and promote. Verify the candidate, independent writer fence, standby status, WAL and document equality before calling the promotion callback. Only call run(authorized=True) with actual approval. All checks use literal boolean results except identify, which returns the pinned target ID. Promotion must acknowledge success. Postchecks require primary status. An uncertain promotion leaves state unknown. Call reconcile() to verify the existing outcome without another promotion. Maintain the fence and redirect clients only after state promoted. A coordinator instance is single-incident and in-memory. Durable incident ownership and physical fencing require host infrastructure.

[Architecture decision](adr/211-connect-operations.md) · [Verification](qa/connect-phase9.md) · [Reviews](reviews/connect-phase9.md)
