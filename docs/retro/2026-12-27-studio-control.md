# Studio Control Center retrospective • 2026-12-27

Class L, G0–G7. Private synthetic checkout only. The [final regression](../qa/studio-control.md) took 311.44 seconds. Three review findings returned to build and were closed before the [scope decision](../reviews/studio-control-scope.md).

## Keep

A process restart between request and approval tested persistence and independent identity together. A real reporting outage during the approved pause showed that the critical path remained active. Separating the clock-driven capacity exercise from this outage avoided confusing simulated history with an unattended endurance test.

## Findings and changes

- Validating file ownership, schema and scope left stored row contents unchecked. SQLite foreign keys cover writes through configured connections. A second writer can bypass those settings. The original tests used only the normal write path for decisions and exports. Tests now insert invalid rows independently, including an unrelated cluster, missing author, absent warning, oversized incident set and an expiry equal to the clock. Read and decision paths reject these records.
- A fresh response can include an old peer. A whole-request failure test could not verify this. The browser walk now ages only the peer and checks both rows.
- The browser used disappearance of a retry message as completion evidence. A loading message can replace it before rendering finishes. Wait for the corresponding HTTP response and completed busy state. Match command and sample replies separately.
- An independent browser runner lingered after the lab closed. The final integrated sequence exited normally. Retain explicit exit status in future runs.

The private journal cannot protect against a malicious host owner. Keep the local-only boundary. No risk waiver or doctrine amendment.
