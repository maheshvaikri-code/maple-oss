# Registered workflow operations · local qualification

[ADR 289](../adr/289-production-operations.md) adds optional operational controls to the [registered runtime](../production-runtime.md). Existing managed author and reviewer sessions keep their permissions. No new dependencies or public listeners.

1. Fence traffic and preserve the pre-upgrade database and independent evidence. Reinstall the gate as owner during maintenance. Reapply the dedicated grants, verify the installed functions and refresh [recovery evidence](../restore-evidence.md#production-release-checks).
2. Provision [individual release identities](../production-admin.md). Check the exact project, deployment fingerprint and revision from each session. Keep individual actions separate from [campaign deployments](../production-rollout.md). Require the campaign command and a separately retained plan pin for progressive rollout.
3. Test [credential rotation and budget denial](../production-provider.md) in isolation. Set the upstream billing cap and confirm [alert routing](../production-health.md) at the site before sending traffic.
4. For rollback stop intake, pause the affected version, reconcile accepted work and independently approve the previous verified deployment. For a code downgrade stop new listeners and workers first. Preserve the upgraded database and use the upgraded evidence reader. Rehearse a database rollback on a separate restored copy and reconcile newer receipts before any cutover.

[Verification](../qa/production-operations.md) used disposable local resources. Live credential revocation, external provider billing, site monitoring integration, cross-host requalification and the 24-hour soak remain outside this run.
