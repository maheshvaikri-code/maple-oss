# Phase 3 · Local candidate

Unreleased on feat/request-contracts, based on 6281d75. The [scope review](../reviews/request-contracts-scope.md) covers implementation 1963102. Commit 56850b0 records [qualification and sign-offs](../qa/request-contracts.md). Package versions and dependencies are unchanged.

Read the [request contract](../request-contracts.md) before adopting this candidate. Clients that send duplicate fields, unsupported framing or extra enterprise keys will see errors. Local resume and cancel still allow empty requests. If a media header is present it must describe JSON. The half-second limit covers rejected RunServer body drains only. Deploy Web with the matching Core module.

Before publishing, check actual client fixtures against all five listeners, address the intermittent identity drill reported in QA, refresh dependency advisories and run hosted CI on the exact release commit. Review compatibility and versioning, then obtain approval for external publication. No release tag, registry upload or deployment was performed.

For rollback, stop admission and restore the previous qualified Core and Web builds together. No migration is needed. Recheck authentication, reviewer identity, command outcomes and malformed input. Keep affected routes closed if equivalent input controls are unavailable. Reconcile command receipts before retrying uncertain operations.
