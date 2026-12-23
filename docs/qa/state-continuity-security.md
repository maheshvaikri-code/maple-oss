# G5 security review · state continuity

**Signed off for the single-machine synthetic preview only.** No blocking
security finding in SC1–SC4. Reviewed changes from c43fdec through ac2585c
against [ADR-176](../adr/176-state-continuity.md). Verified the operating
guide warns against reusing login names after role deletion.

## Boundaries checked

- SharedContext reads and writes use coordination permissions and version
  checks. Any authorized workspace writer can replace a transcript directly.
  Treat role labels and text as untrusted. No agent files are generated.
- Exchange binds the caller to the database session and checks workspace,
  capability and the relevant participant on each operation. Duplicate keys
  cannot replace a request or a reply. JSON validation and 32-row pages
  limit individual operations. Request and result representations omit bodies.
  The SDK and SQL function both require lowercase hyphenated UUIDv4 request
  IDs. Regression checks confirm malformed status and reply attempts return
  INVALID_OPERATION and leave the request pending.
- Recovery requires an owner-configured rule and a current eligible successor.
  A shared grant table lock and fresh READ COMMITTED check serialize recovery
  against regrant. Intervening ownership changes invalidate old rules.
- Reviewed SQL parameters, restricted search paths, installer ownership checks,
  PUBLIC revocations and denial paths. The restore drill uses private temporary
  storage, socket-only PostgreSQL and a stopped synthetic source cluster.

## Independent checks

Ran the four continuity test modules in a fresh local PostgreSQL cluster
with the restore drill enabled. Pytest also warned about the unset default
async fixture loop scope.

```text
.......................                                                  [100%]
23 passed in 3.64s
```

During the initial review in a separate cluster, gave the same two principals mail grants in two
workspaces, submitted in one and tried to poll, read status and reply in
the other. Verified the first request stayed pending and checked the
server log for the synthetic body marker.

```text
Cross-workspace poll, status, reply and request repr checks passed
Server log marker count 0
```

A targeted regex scan of the 14 files changed through ac2585c and outgoing
patch history checked common credentials, private keys, credential URLs,
unsafe deserialization, dynamic evaluation, shell execution and TLS bypass.

```text
files matches 0
history matches 0
```

No dependency added. Audited installed packages in the Python 3.12 test
environment with `pip-audit --local --skip-editable --progress-spinner off`.
The editable package is the source under review.

```text
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Operating limits

Reserve continuity_mail for this use and review existing grants before
installation. Never recycle a login name across identities. Retained mail
and successor rules refer to names. Restrict administrator and backup
access, disable payload logging, and bound transaction lifetimes because
a slow recovery transaction can delay grant updates across workspaces.
The preview does not establish production revocation latency, audit
integrity, retention compliance or safe replay of external actions.
