# Phase 16 retrospective • 2026-12-26

## Facts

Class L. Native PostgreSQL identity, administrator custody, audit export, rotation and cold recovery were tested with synthetic data. [Regression](../qa/studio-resilience.md) took just over five minutes. One monitored KVM client completed. Aroora timed out before scoped execution. There was no production promotion.

## Keep

Use identical approval rules for both shared backends and test the real service entry points. Reconcile the identity revocation in addition to the workflow receipt before authorizing lab promotion. Test a cold copy with useful outstanding access so clearing it has an observable effect.

## Findings and changes

- G4 identified missing session checks at scale. The test asserted storage size and administrative edits, while session validation lived elsewhere. That separation missed the combined acceptance criterion because no single test followed an approval through revocation after growth. The native scale test now covers creation, renewal and denial with 200,000 existing events.
- The CLI probe rotated a key before shutting down a client. The old store could no longer be used during process cleanup. The harness expected clean shutdown and reported an assertion. The revised sequence drains operators before retirement and separately tests rejection on a live administrator. Documented this order in the runbook.
- The drill now validates the generated path before using it in PostgreSQL configuration. The mobile screenshot loop now adjusts the compositor window after each resize.

## Follow-up

Keep native browser and recovery commands in the workflow gate test. Budget for full-directory snapshots and lock duration on long exports. Protect maintenance access and independently retain current manifests and witnesses. Physical fencing, the scoped aroora lane and production retention decisions remain open. No risk exceptions or doctrine overrides.
