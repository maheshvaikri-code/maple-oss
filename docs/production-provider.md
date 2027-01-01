# Operate the registered text worker

Apply these settings to the runner in [the production walkthrough](production-runtime.md#3-start-the-worker-and-activate). Keep the worker environment, secret directory, SDK diagnostics and quota databases private. Studio users cannot set these values. Changing the endpoint or model still requires a matching reviewed release.

## Rotate a key without restarting

Set `MAPLE_MODEL_KEY_FILE` to an absolute path outside the checkout. Use a trusted directory with mode 0700. Have the site secret manager create a regular file owned by the worker with mode 0600 and one link. Its contents must be a single token of 1–4096 printable ASCII characters without spaces, optionally ending in one LF. Keep the directory and its ancestors protected against replacement. Do not put credentials in command arguments, shell history, manifests, logs or browser storage.

1. Provision the new credential upstream under the same reviewed access and budget policy.
2. Stage a new private file in that directory and atomically rename it over the configured path. Avoid in-place edits and symlink mounts.
3. Verify a **new** authorized request against upstream credential audit records before retiring the prior credential. Never replay an uncertain run to test rotation.

The worker checks credentials before registration and reads them again in the HTTP request hook. An empty, missing or unsafe file blocks dispatch even when `MAPLE_MODEL_KEY` is present. When the file setting is absent, legacy `MAPLE_MODEL_KEY` remains available. Rotate environment-only credentials by replacing the service environment and restarting the worker.

For emergency revocation, stop new submissions, revoke at the provider and move the file out of the configured path on each worker. Stop affected workers and reconcile in-flight requests with independent evidence. Removing a file cannot cancel a request already authorized or invalidate copies elsewhere. An idle worker can remain registered until its next attempt. Restore an approved key and restart any exited worker before resuming traffic.

## Reserve provider spend

The existing `--tokens-per-minute` reserves 1024 units per admitted goal in `quota.db`. The agent also checks reported total token usage against 1024 after generation. Rejected responses may still incur charges.

For a second admission limit, configure both settings below in the worker environment. This illustrative policy reserves $0.02 per attempt and allows up to $10 of reservations per UTC day.

~~~sh
export MAPLE_MODEL_DAILY_MICROUSD=10000000
export MAPLE_MODEL_ATTEMPT_MICROUSD=20000
~~~

Each value is a positive integer in millionths of a US dollar, up to 2147483647. The attempt amount must fit the daily limit. Omitting both disables daily admission. Use a conservative upper bound that covers input, output and any other provider fees. Set a hard upstream limit separately because actual billing can exceed a reservation.

Workers sharing the same trusted local state directory and tenant share daily reservations through `spend.db`. Configure every replica consistently and preserve the file across restarts. Allocate budgets separately across hosts. The worker reserves before sending and never refunds an ambiguous attempt. Daily denial can still consume the minute reservation. A changed daily ceiling conflicts with existing quota policy. Schedule policy changes at a UTC window boundary with all affected workers drained, retain the old state and use a fresh private state directory.

## Respond to suspension

A failed response effect, including a timeout, rejected credential, invalid response, quota refusal or ledger failure, leaves the run for reconciliation. The worker logs `model_dispatch_suspended` with the delay, withdraws its registration after the transition and waits outside the lease for 30 seconds or the remaining daily denial interval, whichever is longer. SIGTERM interrupts the wait. The worker rechecks credentials before registering again and exits on invalid local configuration. The next eligible run probes recovery. There is no automatic retry of the failed effect, redirect or fallback endpoint.

This breaker covers one serial worker. Other replicas have independent cooldowns and restarting clears the delay. Monitor registration, queue age, suspension logs and uncertain runs together. Pause admission during sustained failures, check credential availability and upstream health, and reconcile each uncertain result before deciding whether a separate submission is safe. The SDK timeout remains 15 seconds per HTTP operation. Keep a supervisor deadline inside the 60-second lease.
