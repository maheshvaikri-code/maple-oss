# Web Fleet engineering retrospective · 30 December 2026

The browser, access and queue tests exposed failures that successful workflow tests missed. A lost review response required retaining the original key. A confirmed write followed by a failed refresh needed a separate receipt. Permission to attempt a worker change was insufficient evidence that the change committed. The control now records its target and applied revision in the same transaction.

Keep the dropped-response and concurrent-read tests in the Web gate. Keep browser startup separate from page assertions when diagnosing failures. The Firefox launch timeout on this Mac remains unresolved. Collect complete three-engine evidence before reconsidering [release entry](../releases/web-enterprise-preview.md).

Disposable accounts and retained checkpoints proved the lab workflow with a live local database. A durable installation, real identity federation, external effects and physical device qualification require separate scope. No production readiness decision was made.
