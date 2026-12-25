# Observe resilience · local checkpoint · 25 December 2026

G0 through G5 completed locally with independent G6 entry review. No publication or promotion. Preserve the separate-disk, dropped-receipt and restart tests for future changes. Comparing canonical full event records catches changes that count-only checks miss.

The QA stress probe reached the gateway's request limit because the test budget counted new rows while the gateway counts attempts, including replays. The resulting pending records were recoverable. Future site plans should include a per-listener request ledger in the trial driver, with explicit allowance for negative probes, retries and unrelated traffic. Keep production rate limits intact and use dedicated disposable listeners.

The ten-thousand-row exercise measured local storage only. Draining that much data through a rate-limited collector will take much longer. Plan capacity around the slowest replica and avoid inferring a recovery objective from local enqueue timing. Revisit after site qualification. No production risk exceptions requested.
