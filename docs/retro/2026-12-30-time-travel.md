# Time Travel retrospective · 30 December 2026

## Outcome

Phases 58–65 delivered the [approved preview](../reviews/time-travel-scope.md) on a local branch. The original comes from multiple durable worker processes. A separate immutable index serves read-only replay. Forks execute only the fixed local workflow suffix. No live account, provider, effect, site deployment or public package was involved.

## What the checks caught

- Selection validation initially accepted an eligible supplier even if the chosen strategy ranked another supplier first. The validator checked feasibility alone. A second check now verifies the ranking without invoking a workflow handler. The test suite exercises all 448 combinations of the selected price, deadline, agent, model and checkpoint samples.
- A fresh branch appeared stale on immediate replay. The UI compared serialized text. The server returned in-memory objects after creation and PostgreSQL JSONB objects on replay. Those representations can have different key orders. The initial browser test retried a lost response, so both of its objects had already been read from storage. That test never checked the ordinary first-success path. The [review](../reviews/time-travel.md) reproduced the error. Structural comparison now accepts reordered fields and rejects a changed nested price.
- Two new files lacked source attribution. The repository checker caught both. The final check covered 243 files.

## Changes to verification

The application workflow runs the Python checks and the browser exercise. The browser test now covers both immediate success and lost-response recovery. Future interfaces returning stored evidence should exercise both response paths before release. A change after INSERT also belongs in the rollback test. Simulating only a failure before INSERT would miss accidental early commits.

## Limits

The [test record](../qa/time-travel.md) covers a short, single-host lab. Bounded storage and independent worker processes provide no evidence for geographic failover, long-term archival or arbitrary production workflow replay.
