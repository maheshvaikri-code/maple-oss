# Private release candidate e40f6ea

The [combined qualification](../qa/distributed-work.md) covers the wheel
`maple_oss-2.3.0.dev0+ge40f6ea-py3-none-any.whl`. These are private
checkout artifacts. No published release, production deployment, Gold
Build promotion or application change.

| File in dist | SHA-256 |
| --- | --- |
| MAPLE-distributed-e40f6ea-mac-arm64-py312.zip | `7fd05967178c265f6208a1ef17bee65658e72f045199847d24dfa6885f40a010` |
| MAPLE-distributed-e40f6ea-linux-x86_64-py314.zip | `7fb18c9915a2442f92272cfda9d1af5f3b9c57bc20659e0a5f1447839ec8cbce` |
| MAPLE wheel inside each kit | `23b42048a167e0707a8f191b002cd059dc9c8c5e913a7a4c0eae334e019d283b` |

Verify the outer digest, extract into an empty directory and follow
START_HERE.md. A broker and database are separate prerequisites for live
use. Choose a new isolated authority first. The internal interfaces are
opt-in previews. Legacy Agent defaults and ordinary NATS routing remain
unchanged.

## Upgrade sequence

1. Freeze admission, drain active workers and keep the old deployment
   available offline. Securely retain a tested database backup and
   independent grants, receipt and quota evidence.
2. Under the dedicated owner apply Database.install() and install_exchange()
   before granting access. Repeat intended worker grants to provision
   function execution. Give only the trusted inventory role read access to
   the new mail_limits table. Validate pinned definitions.
3. Configure [routing](../secure-routing.md), [workflow stages](../durable-graph.md),
   [mail capacity](../exchange-quota.md) and [evaluation](../durable-evaluation.md)
   separately. Isolate authorities, capability domains and ledgers.
4. Verify discovery and denied requests, then reconcile history and replies
   before reopening traffic. For rollback, freeze again. Preserve the new
   history, avoid destructive schema changes and never restore an old
   authority without reconciling every later admission and revocation.
   Older code cannot enforce or verify these new controls.

Hosted CI, production control-plane approval, physical power recovery,
production election, operator-managed retention and the 24-hour soak
remain outstanding. Do not use these kits to authorize a cutover.

The accompanying MAPLE-distributed-e40f6ea-evidence.zip contains the
per-test status export, selected trial transcripts, redacted role reports,
synthetic ledgers and documentation. Verify SHA256SUMS inside the archive.
Host digests were compared before removal. The archive omits credentials.
