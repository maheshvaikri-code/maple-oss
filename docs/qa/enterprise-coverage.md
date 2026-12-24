# Enterprise qualification coverage

## December 24 supplement

The [enterprise controls record](enterprise-controls.md) adds disposable
promotion, two-broker issuer rollover, keyed choices, custody windows,
ordered replay and compatible worker rollback. Hosted Linux ran the same
756 selected cases as the local export. Results do not generalize to a
production site or a full database downgrade.

The [routing trial](secure-routing.md) and [combined run](distributed-work.md)
extend coverage to live Agent discovery, denial after retirement, parallel
workflow leases, case replay and quota recovery across three hosts.
[Independent checks](distributed-work-independent.md) cover contention,
upgrades and batch limits. The [earlier failover trial](three-host-pools.md)
used a separate build. Production fencing and endurance remain open.

## Historical inventory

This inventory maps the [roadmap](../roadmap.md) at `28cd905` to existing
tests and earlier local reports. Each report applies only to its recorded
build and environment. See the [candidate results](two-host.md) for new runs and
[history](two-host-history.md) for interruptions. Release approval is pending. Short filenames resolve under [tests/durable](../../tests/durable/).
Risk IDs refer to the [risk register](../risk/register.md). All nine remain open.

## Enterprise controls and recovery

IDs follow [hardening](../plans/enterprise-hardening.md),
[continuity](../plans/state-continuity.md), [restore](../briefs/restore-evidence.md)
and [reconciliation](../briefs/enterprise-reconciliation.md). The ER prefix
distinguishes reconciliation criteria from risk IDs.

| Criterion | Existing test modules | Prior observation | Remaining evidence and risk |
| --- | --- | --- | --- |
| EH1 | `test_enterprise_access.py`, `test_coordination.py` | [Committed revocation was workspace scoped](enterprise-hardening-independent.md) | Inventory trust boundaries, measure in-flight work and grant lock waits (E2, E8). |
| EH2 | `test_enterprise_access.py`, `test_secure_handoff.py` | [Successor recovered without notice and history identified actors](enterprise-hardening-independent.md) | Reconcile orphaned assignments and external effects before dispatch (E5). |
| EH3 · phase 1 | `tests/broker/test_secure_nats.py` | [Nested invalid Unicode rejected on both endpoints](enterprise-hardening-independent.md), [route denials](distributed-hardening.md) | Exercise independent brokers and general Agent routing. [CA reload left a session active](enterprise-rotation.md) (E1). |
| EH4 · phase 2 | `test_readiness.py`, `test_failover_drill.py` | [Missing fencing, receipts and replay blocked readiness](enterprise-hardening-independent.md) | Prove external fencing through partition and former writer return. Measure recovery time and loss against agreed targets (E4, E9). |
| SC1 · workstreams 1–2 | `test_shared_context.py` | [Ordered turns and facts survived client change](state-continuity.md) | Verify redaction, export, provenance, classification, forgetting and capacity per trust domain (E2, E7). |
| SC2 · workstream 3 | `test_exchange.py` | [Lost responses and conflicting retries](state-continuity.md) | Set quotas, expiry and backpressure. Prevent login reuse (E6, E7). |
| SC3 · workstream 4 · phase 3 | `test_succession.py`, `test_coordination.py` | [Regrant and handoff prevented stale takeover](state-continuity.md) | Exercise unavailable successors and workflow graph recovery beyond configured rules (E5). |
| SC4 · workstream 5 | `test_state_continuity.py` | [Process replacement and cold restore](state-continuity.md) | Confirm independent failure domains and compare external records before resuming (E4, E9). |
| R1–R3, ER1 | `test_inventory.py`, `test_evidence.py`, `test_restore_evidence.py`, `test_reconcile.py`, `test_enterprise_recovery.py` | [Pinned restore](restore-evidence.md) and [stale copy detected by current receipts and grants](enterprise-reconciliation.md) | Independently retain current grants, identity inventory, receipts and side-effect records (E6, E9). |
| ER3 · workstream 6 | `test_identity_drill.py` | [Database permission removal and local promotion](enterprise-reconciliation.md) | Bound revocation across every pool, broker and worker. Review privileged changes (E1, E6, E8). |
| ER2, S2 · workstreams 7–8 | `test_audit.py`, `test_archive.py`, `test_readiness.py` | [Audit interval and hold checks](enterprise-reconciliation.md), [interrupted publication and competing writers](site-qualification.md) | Prove denied-event collection, restricted custody and delivery alarms. Verify retention, legal holds and backup expiry per store (E3, E7, E9). |
| Phase 4 | `tests/monitoring/test_distributed.py`, `tests/monitoring/test_distributed_boundaries.py`, `test_secure_handoff.py` | [Linked spans and replay-safe evaluation counts](distributed-hardening.md) | Streaming recovery and distributed evaluation scheduling remain open. |
| Phase 5, R4, ER4, S4 | `tests/test_ci_workflows.py`, `tests/test_release_workflows.py`, `test_soak.py`, `test_load_harness.py` | [Installed kit](site-qualification.md), [light-load smoke](durable-soak.md) | Verify compatibility, hosted CI, dependency inventory, provenance, rollback and deferred full-rate soak on the frozen candidate (E7). |

## Site exercises

The [three-host plan](../plans/site-qualification.md) requires a separate
observer, primary and standby. The [Mac and KVM trial](../briefs/two-host.md)
uses one Linux database host. Cross-host replay succeeded. Independent database failover
remains unverified.

| Criterion | Existing test modules or procedure | Prior evidence and remaining check |
| --- | --- | --- |
| S1 | `test_site_workflow.py`, `test_site_handoff.py` | [Local promoted peer completed the original receipt](site-qualification.md). Repeat with independent fencing and an external ledger (E4). |
| S3, K1 | `tests/test_site_preflight.py` | [Earlier Mac observer and simulated Linux profiles](site-qualification.md). Verify matching 17 and 18 toolchains, mixed-version refusal, freshness, host uniqueness and wheel identity on the candidate. |
| K2 | `test_site_exchange.py` | Candidate checks cover distinct logins, wrong actor or content, incomplete verification and duplicate suppression. Record a fresh execution with the same request ID throughout. |
| K3 | [Operator trial](../plans/two-host.md), [exchange CLI](../site-exchange.md), [workflow CLI](../site-workflow.md) | Require pinned Linux Python 3.14 and PostgreSQL 18 evidence, explicit invalid-credential refusal, queued work after isolated restart, exact results and cross-host replay. A local subprocess test alone cannot establish this. |
| K4 | [Operator measurements and teardown](../plans/two-host.md) | Record resource use, timings and cleanup of the disposable unit and tunnel. Keep these measurements separate from availability targets. |
