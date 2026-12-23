# Durable runtime cold restore drill

G3 SRE evidence, 2026-12-23. Source checkout at 4a71c85 with local durable
runtime changes. Darwin arm64 Mac18,5, 12 CPUs, 16 GiB RAM, Python 3.12.16.
One local machine, no broker. The deterministic workload uses two pure echo
jobs, one submitter and one worker. The cold backup consumed 39 MiB on disk.

## Reproduce

Use an unprivileged account with the durable extra installed and matching
PostgreSQL 17 initdb, pg_ctl and postgres binaries on PATH. Run from the
repository root.

```sh
python -m tools.durable_restore_drill
```

Each run retains a new private directory under /tmp containing the source,
backup, restored cluster, server log and independent receipt ledger. Allow
about 120 MiB per run here. The script uses trust authentication only on a
private Unix socket inside each cluster. It ignores MAPLE database settings
and accepts no existing data directory. Use only synthetic data.

## Reconciliation procedure

1. Stop dispatch and admissions. Keep old workers disconnected. Verify
   PostgreSQL has shut down cleanly before copying the entire cluster.
   This fixture has no external tablespaces or WAL paths.
2. Leave the backup untouched. Start an isolated copy with the original
   PostgreSQL version and new socket path. Keep workers stopped.
3. Compare every acknowledged key, run ID, version and acceptance time
   against the external receipt ledger, including total row count. Stop on
   mismatch. This drill injects a missing record into a separate in-memory
   control ledger to verify refusal. It then checks the real ledger before
   and after rerunning schema installation.
4. Check the completed result and the queued job. Only then register the
   replacement worker. Verify exactly one task runs and check its output.
   If verification fails, preserve the logs and keep both clusters offline.
   For rollback, keep the original cluster fenced until the operator has
   accounted for any changes on the restored side. Never run both as writers.

## Observed results

The final script passed twice in fresh directories. The first run took
0.166 s through restart and first result, 0.260 s from copying the backup
to reconciliation and 0.504 s from recording the last receipt to reconciliation.
The second run printed the following.

```text
private drill retained at /tmp/maple-restore-2dxc38f_
PostgreSQL 17.12 fsync=on synchronous_commit=on full_page_writes=on Unix only
offline submission refused: UNSAFE_SOCKET
restart through first result: 0.167s
negative control: receipt mismatch, keep workers stopped
restore through reinstall and reconciliation: 0.259s
last admission to reconciliation: 0.520s
2/2 receipts matched before and after reinstall, 0 missing, 0 extra
queued task completed after reconciliation, both servers stopped
```

The stopped server had removed its socket. The client refused admission
during socket validation. The source retained exactly one acknowledged job
across that restart. The backup loss window was zero acknowledged writes
because admissions remained stopped from the cutoff. The measured pause
includes shutdown, backup, restoration and reconciliation.

Black, isort, Flake8 with an 88-character limit and mypy with
`--follow-imports=silent` passed on the script after fixing two E501 findings.

Dispatch control here means withholding worker startup. This drill covers
a clean shutdown and same-version reinstall. Independent hosts, online
backups, post-backup writes, mixed-version migration, crash recovery and
external provider reconciliation need separate evidence. Before resuming
real effects, reconcile the provider's ledger and quarantine unknown outcomes.
