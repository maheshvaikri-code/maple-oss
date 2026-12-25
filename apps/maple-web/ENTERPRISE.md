# MAPLE Observe Enterprise · local operator guide

See [distributed operations](OPERATIONS.md) for paired collectors, scoped roles, local Qwen metering and incident routing.

Collect signed files from distinct trusted producers into tenant-specific Core ledgers. View quality, tail latency, model usage and recent event metadata through a read-only loopback console. Collection is an explicit operator action. Neither the extension nor the offline demo sends telemetry.

## Try a disposable browser producer

Use the source checkout, a trusted local POSIX account and Python 3.11+ with MAPLE Core available. On the [comparison page](http://127.0.0.1:4173/) expand **MAPLE Observe** after a run and choose **Download JSON**. Verify the file is the intended private synthetic report. Use a fresh directory and the actual download path.

```sh
cd apps/maple-web
export PYTHONPATH="$PWD:$PWD/../..:$PWD/../maple-bot/src"
umask 077
lab=$(mktemp -d)
mkdir -m 700 "$lab/north"
python -c 'import secrets,sys; sys.stdout.buffer.write(secrets.token_bytes(32))' > "$lab/north/desk.key"
install -m 600 "$HOME/Downloads/maple-web-observe.json" "$lab/report.json"
python enterprise.py sign-web --tenant north --producer desk --input "$lab/report.json" --key "$lab/north/desk.key" --output "$lab/batch"
python enterprise.py collect --root "$lab" --tenant north --producer desk --batch "$lab/batch"
echo "$lab/readers/north.token"
python enterprise.py serve --root "$lab" --tenant north --session-dir "$lab/readers"
```

Open the printed loopback URL in a dedicated browser profile. Read the indicated token file privately and paste its contents in **Session token**. A session lasts 900 seconds by default. Select a group and **Refresh** to see newly collected events. **Close session** clears the page. Anyone with a copy of the bearer can reopen until expiry or server shutdown. Stop with Ctrl+C. To restart, reuse the private root and choose a new session directory. Leave old tokens out of logs, tickets and URLs.

## Multiple producers and tenants

- Use distinct operator-controlled directories and unique 32-byte random keys for each tenant and producer. The collector reads `ROOT/TENANT/PRODUCER.key` and stores `ROOT/TENANT/events.db`. Use stable local directories owned by the operator, mode 0700, and regular owner-only files mode 0600. Tenant and producer names start with a lowercase ASCII letter followed by up to 47 lowercase letters, digits, hyphens or underscores. Use pseudonyms throughout.
- For separate hosts provision only that producer's key at the source. Run sign-web at the source with its copy. Transfer the signed batch through an approved confidential channel. The signature protects integrity, not confidentiality. Source review matters because signing an edited download can attest false measurements. Never import raw prompts or business identifiers. The collector selects tenant and producer from trusted operator settings. Repeat collect for each signed batch. Success reports added events. Exact replay adds zero. Conflicting IDs reject the transaction. Signing never overwrites output. Operational failures exit 2.
- Use the existing [Core export](../../docs/observe.md) for model calls, evaluations and server agents. For example, with the appropriate private paths and key, run `python -m maple.observe --db "$source" --tenant north export --producer bot --key-file "$key" "$batch"`. Import with collect and producer bot. Limit Core batches to 1,000 events and 2 MiB. Avoid overlapping sources for the same measurement. Deduplication is scoped to tenant, producer and event ID.
- The web bridge accepts 1–50 traces in a Phase 7 report of at most 64 KiB. It checks the shape and derives events from traces, disregarding rollup values. Each workflow and its agent children share a trace ID. A scored pass maps to 10,000 basis points and a mismatch to zero. A review or no-match maps to miss. Timeout and failure map to error. No raw predictions are stored. The separate four-event **Export metrics** download is not a Phase 7 report.
- Serve up to 32 existing tenants by repeating `--tenant`. The console reads only the ledger for the bearer. The browser never receives signing keys. Use `--port` to change 4176 and `--ttl` for 1–3,600 seconds. Session files are private and remain on disk after expiry. A server restart invalidates all old tokens. Restrict access to the OS account and never expose this port publicly. No federated identity, user-level access log or tamper-proof archive is provided.

## Interpret a scorecard

Each request compares two adjacent UTC windows of 1, 24 or 168 hours. Both exclude the upper endpoint. If retention cuts into the baseline, select a shorter window before signing in. A missing earlier sample is distinct from a measured zero. Each ledger holds up to 100,000 events. Scorecards support up to 1,000 groups per kind. The latest 50 events across both windows appear below the selected group.

Workflow events group by workflow, agents and explicit evaluations separately by agent, and model calls by model. Quality uses only scored events. P95 uses timed events. An error triggers a group alert. A latency regression needs a rise over 25% and at least 10 ms. A quality regression needs a drop over five percentage points. Both require three observations of that metric in each window. Alerts are computed on request. No notifications are sent.

Token attribution uses measured model counts and explicit Core rate cards. Prompt includes cached tokens and completion includes reasoning. Missing usage or pricing leaves the affected total unavailable. The dollar view retains nine decimal places. Browser ticket classification produces no model token billing record. Reconcile actual charges with the provider before billing.

Use Core's [backup, retention and replay controls](../../docs/observe.md) on the tenant ledger. The operator owns retention for downloads, backups, keys and derivatives. No automatic deletion. To withdraw the preview stop the listener and collection. Existing v1 ledgers remain readable with Core.

## Qualification

From apps/maple-web with the environment above and Chrome installed run `npm run build` and `PYTHON=python node tests/enterprise.mjs`. See [test evidence](../../docs/qa/observe-enterprise.md).
