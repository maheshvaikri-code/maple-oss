# Light-load durability soak

Use [the harness](../../benchmarks/durable_soak.py) on an isolated lab with
an installed schema, Python 3.11+ and the durable extra. Supply the schema
owner via MAPLE_PG_USER and MAPLE_PG_DATABASE, set MAPLE_PG_SOCKET to the
private local PostgreSQL socket and leave MAPLE_PG_HOST unset. Keep the
host awake. Choose a fresh output path for each run.

```sh
MAPLE_TEST_POSTGRES=1 python -m benchmarks.durable_soak > soak.jsonl
```

One worker accepts one synthetic 4 KiB request per minute for 1,440
intervals. Each step sleeps 50 ms. During idle time the worker renews its
45-second registration. The harness waits through the final interval,
withdraws the worker and reconciles every receipt from an in-memory SQLite
ledger against the authoritative run, task state and output. Every run must
succeed with one completed step and the expected output. No live worker may
remain discoverable in this workspace. The database retains the test
workspace, grants, definition, expired registration and run data.

Watch the JSONL progress count. Require exit code 0, a final complete event,
1,440 verified runs and at least 86,400 elapsed seconds for the default
profile. A missed processing deadline, lost renewal or incorrect result
fails the probe. A missing final event leaves the run unverified. Inspect
the workspace and receipt IDs in the log before starting another run.
A new invocation creates a fresh workspace.

This measures idle renewal and single-worker accounting. The independent
[load benchmark](../../benchmarks/durable_load.py) covers concurrent load.
The light profile cannot establish 24-hour throughput at 25 submissions per
second, restart recovery, memory stability or physical host failover.

## Local smoke evidence · 2026-12-23

Python 3.12.16, PostgreSQL 17.12, Darwin arm64. Combined tests for the soak
and shared load accounting printed `24 passed in 2.15s`. A separate
`--samples 1 --interval-seconds 48` run covered an idle period longer
than the original registration. Its final line was

```json
{"event": "complete", "workspace": "soak_f139f19e3ee74f1990db36ffd7a56e64", "profile": "light", "verified": 1, "elapsed_seconds": 48.012}
```
