# Worker rollback rehearsal

This local drill exercises a single pure `echo@1` worker on the current durable
schema. Use a trusted, separately installed `e40f6ea` CLI with its PostgreSQL
driver, a current checkout with the durable dependencies, and PostgreSQL 17
tools on `PATH`. Run as an unprivileged user on a Unix host. Verify the old
artifact independently before running it. The version check detects a wrong
build but cannot authenticate an executable.

```sh
python -m pytest -o addopts= -q tests/durable/test_rollback.py
python -m tools.durable_rollback_drill --previous-cli /absolute/path/to/old/env/bin/maple
```

The second command initializes a private Unix-socket-only cluster under
`/tmp`. It accepts no database address. The current code installs the schema
once, completes one submission and queues another. The drill stops all
activity, retains both receipts and histories in memory and restarts the
same data directory. It never runs a schema downgrade, reinstall or restore.

A substituted receipt must block dispatch. The drill then uses the original
ledger and requires the exact CLI version `MAPLE v2.3.0.dev0+ge40f6ea`, both
receipts with no extras, the expected plan and inputs, both original histories,
the first result and a queued second run. The previous CLI runs as the worker
login. Its first poll must process one task and its next poll must find none.
Success requires both original receipts, both expected echo results, unchanged
completed history and exactly one claim, completion and success appended to
the queued history. The stopped cluster and server log remain in the printed
private directory for inspection.

On any unexpected failure, keep workers and admissions stopped. Preserve
the ledger, logs and database for reconciliation. Resolve missing receipts,
incompatible work or uncertain effects with the service owner before resuming.
Never replay missing work blindly.

Hosted unit checks cover refusal logic. The live exercise needs the separate
prior artifact. Its evidence applies only to this synthetic workload with
exclusive access. Other workflows, mixed-version fleets, schema rollback and
production recovery require separate verification.
