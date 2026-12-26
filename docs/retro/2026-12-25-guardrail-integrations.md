# Phase 6 retrospective · 2026-12-25

Three parallel implementations used a shared, content-free policy callback. The [verification record](../qa/guardrail-integrations.md) ties the components together using the actual agent stream, a private ledger and a disposable authority.

- Independent probes confirmed that revocation during an observer call can prevent dispatch even after an allow evaluation. Keep decisions and confirmed transitions separate in the next visual inspector.
- An operation name with two 64-character components fits Connect but exceeds the policy limit once the separator is included. The guide now explains this boundary. Show it during visual authoring.
- A shared entry budget can race across parallel child graphs. Replay supports one nested branch per fork. Coverage groups edges by their policy targets. Visualize this limitation before displaying route percentages.
- Decision counts include repeated evaluations. Retain idempotent transition and usage identifiers. An operational ledger can fill up or prune old events, so the next inspector must expose incomplete coverage and identify the source of each result.
