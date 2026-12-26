# Phase 4 retrospective · 2026-12-26

G0–G7 covered local engineering and verification. The [qualification record](../qa/supply-chain.md) and [handoff](../releases/supply-chain.md) capture remaining hosted checks.

The first green regression missed two evidence defects. Matching npm package counts did not establish which lock npm selected. Matching Bandit file names did not establish that individual severity counts agreed with findings. The original fixtures exercised only one lock and trusted the aggregate. Keep tests for an alternate equal-size lock, dangling links, invalid count types and inconsistent per-file totals.

The broker metrics test assumed a burst would fill the queue. With concurrent delivery that assumption depended on scheduling. A bounded event now controls the test precondition and the counter must match all typed refusals. Preserve explicit synchronization in future broker tests.

The installed browser walks and local registry trials were useful integration checks. Cache-only advisory lookup cannot demonstrate current security status. No policy or doctrine change proposed.
