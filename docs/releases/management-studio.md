# Phase 12 local handoff

Internal checkout candidate on feat/management-studio. The runtime is f73b308. The follow-up ac94dc8 adjusts optional Playwright captures on macOS. No release number, tag, external push, deployment or migration. The [operator guide](../management-studio.md) covers the disposable lab and role provisioning. [QA](../qa/management-studio.md) records scope and limitations. Studio runs from the checkout and is outside the installed client SDK.

## Rollback and recovery

1. Stop the affected Studio process and invalidate its session key. Secure downloaded evidence per site retention rules. Identify requests whose acknowledgements were lost.
2. Check the Phase 11 inbox and active version before resubmitting anything. Preserve pending changes. Reconcile published versions with listener acknowledgements. If needed, reverse an approved change with a separately reviewed higher version.
3. Use the existing Phase 11 operator CLI and a separate checkout of 824ab76 to restore the preceding UI. No database restore is needed for a UI rollback. Confirm access, agent discovery and retained decisions before resuming operator work.

## Before broader rollout

Require hosted checks and current dependency advisories for the actual publication candidate. Validate with a screen reader and native zoom on the intended devices. Recheck enterprise role provisioning, data retention, accessibility and load in the target environment. Keep all operator servers loopback only. The 24-hour soak remains deferred.
