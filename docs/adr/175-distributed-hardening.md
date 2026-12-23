# ADR-175 · Isolate distributed capabilities

Use opt-in modules. Preserve existing Agent security refusals and expose a
dedicated direct NATS channel with TLS and per-identity subject permissions.
Bind both ends to one explicitly configured edge. Recheck separation policy
against the delivered envelope. Shared wildcard subscriptions cannot
authenticate a claimed sender. Do not rely on caller-supplied origin tags.

Use the existing PostgreSQL authority with session_user and workspace
checks for durable handoff and memory. Use explicit installation. A second
coordination service would introduce competing ownership paths. Retain
receipts and audit history. Provide read-only retention and promotion
checks before considering destructive automation. Host fencing requires
external proof. No automatic election from local health signals.

Observability may propagate opaque IDs in Message.metadata only. Never
use them for authorization or include application payloads in telemetry.
Governance boundaries are explicit peer trust, workspace isolation, minimum
privileges and no automated deletion. Review independently before release.
