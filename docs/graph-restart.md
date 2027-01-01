# Resume a synthetic graph after shutdown

Use this procedure for an owner-controlled local exercise. The launcher owner can access the synthetic data, all private session keys and the PostgreSQL files. Keep the directory out of source control and shared or synchronized folders. Never point the launcher at a downloaded, untrusted or production database.

## Start the exercise

Use the [Studio prerequisites](studio-ecosystem.md#start-a-private-exercise) with matching PostgreSQL binaries on PATH. From the checkout, use an unprivileged POSIX account.

```sh
mkdir -m 700 "$HOME/maple-recovery-lab"
export PYTHONPATH="$PWD/apps/maple-web:$PWD/apps/maple-bot/src:$PWD"
python -m tests.studio_lab --unified --graph-home "$HOME/maple-recovery-lab" --recover-graphs
```

Keep the terminal private. Open the two loopback addresses in separate profiles. Use the matching keys. Reserve the graph decision key for the reviewer.

| Launch mode | Saved designs and notes | Registered runs | Release authority on startup |
| --- | --- | --- | --- |
| Unified lab | Temporary | Temporary | None |
| Add a graph home | Retained | Temporary | None |
| Add a graph home and recovery | Retained | Retained in per-environment PostgreSQL | None |

## Rehearse a restart

1. In development, [save, simulate and approve an invoice](studio-graph-delivery.md#try-the-invoice). Submit 12500 and record the version, fingerprint and run ID. Wait for the payment approval. Leave the visit pending.
2. Stop the launcher normally and wait for shutdown. Reuse the same path and both flags. Use the newly printed addresses and credentials.
3. Select the same project and environment. Load the original saved version. If it has a test recipe, recreate matching synthetic agents and rerun the saved suite. Request review. A changed binding or graph cannot substitute for the registered plan.
4. The reviewer compares the fingerprint and uses the new key to approve the release. This starts a replacement worker. Open the original receipt in **Execution → Workflow Runs**. Check the recorded progress and the pending visit before approving it in **Governance → Human Approvals**.
5. Check completion under the original ID. If a response is lost, look up that ID before submitting more work. A different ID creates a different run.

The lab never reconnects a worker solely because a database exists. A reviewer decision can authorize processing of outstanding work for the entire version. Check the environment and version before deciding. Never repeat an uncertain effect. Reconcile it with independent evidence.

## Operator responsibilities

Keep the full project directory private. Stop the launcher before taking a consistent copy. Preserve ownership and modes, use matching PostgreSQL binaries and try restores only in an isolated path. If the launcher dies unexpectedly, verify the related server is offline before reopening. Do not remove locks, alter the database or force a startup to bypass a refusal. A missing or mismatched store requires a consistent backup.

Live providers, real payments, automated failover, replicated storage and unattended service installation are outside this exercise.

![Project history showing locally retained runs](qa/graph-restart.png)

## Limits

Development and staging have separate execution databases and release histories. The lab admits up to 32 registered runs per environment across restarts. Use a new private home for a separate trial when full. Retired versions remain closed. Active processes, session keys and the per-session project meter do not survive shutdown. The worker start limit applies to each release within a session. Registered version fingerprints cover the original simulation and component bindings. Save a new version for different settings. Recreating the original binding requires the same agent configuration, identity and revision.

The tested configuration used PostgreSQL 17.12 on the Mac. Use the same major version to reopen an existing database. An unexpected launcher exit can leave the separate PostgreSQL child online. The launcher refuses to start a second server against an active data directory. Treat a stale PID file as a reason to investigate. A worker can finish an already admitted transition before it detects a lost parent.
