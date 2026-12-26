# Phase 7 · Local Graph Designer candidate

Implementation b738368, [operator guide](../graph-designer.md), [verification](../qa/graph-designer.md), [change log](../../CHANGELOG.md). New capabilities are opt-in through the CLI. Existing agent and workflow entry points remain unchanged. There is no service installation, production database migration or new dependency.

## Start and verify

Use a private local terminal and launch the installed module with `python -m maple.designer`. Open the printed editor link, validate the sample and save. Run with and without synthetic approval. Use the auditor link to inspect the pinned version. Stop with Ctrl+C. The default store disappears on exit. Use a new owner-only directory and an explicit store file to retain history.

## Rollback

Stop the server to invalidate links, then preserve the entire private workspace if it needs to survive rollback. Return to the pre-designer installation. Other MAPLE services require no change. To reopen saved history, use the compatible designer build with the same private workspace. Do not point an older or unrelated application at the store.

## Release boundary

Local development only. No push, merge, package upload or deployment. The package build retains existing version metadata. Before an external release, select a new version, run the full suite and advisory audit on the exact release candidate, complete enterprise qualification and obtain publication approval. Manual assistive technology testing remains open.
