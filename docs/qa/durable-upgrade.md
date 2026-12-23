# Populated upgrade, stalled work and rollback rehearsal

2026-12-23 · [Executable drill](../../tools/durable_upgrade_drill.py)
· [Replication warning regression](durable-commit-loss.md)

Use the development wheel from 3997834 installed with its durable extra in a
separate virtual environment. Pass only a trusted executable. Run from the
current checkout with the durable extra and PostgreSQL 17 tools on PATH.

```sh
python -m tools.durable_upgrade_drill --previous-cli /absolute/path/to/old/bin/maple
```

The old CLI creates the previous schema and queues a synthetic receipt.
The new submitter rejects that old authority before any replay. The drill
cold-copies the stopped database, runs the current transactional install
over the populated source and checks the receipt and all revisions. With
workers withheld, the runbook alert must fire after 30 seconds on two
successive polls. The old worker processes the task on the new schema.
The gauges clear, then a current worker processes a second receipt.

A copy made before the second admission lacks the new receipt. The
rollback rehearsal keeps all workers stopped on that copy. The upgraded
source is reopened and both results are checked again. All private
clusters and ledgers remain under the printed lab path.

## Local evidence

Python 3.12.16, Darwin arm64, pg8000 1.31.8, PostgreSQL 17.12, one host
with Unix sockets. Exit code 0.

```text
MAPLE v2.3.0.dev0+g3997834
old schema refused: SCHEMA_UPGRADE_REQUIRED
stalled work detected 31.483964
stalled work detected 32.496476
old worker on upgraded authority completed, alert cleared
upgraded authority verified both receipts
rollback blocked: receipt mismatch, keep workers stopped
old schema refused: SCHEMA_UPGRADE_REQUIRED
in-place downgrade refused without changing receipts
authoritative results intact, all servers stopped
```

This verifies compatibility of a previous echo worker on a single writable
database. Older clients do not recognize interrupted synchronous commit
warnings. Upgrade every writer before enabling protected replicated traffic.
The alert predicate was evaluated locally. No paging service was contacted.

The drill also reinstalls the earlier SQL over a stopped copy of the
upgraded authority after reopening it in isolation. The compatibility
marker belongs to the installed submit function. Replacing that function
removes the marker and current writers refuse submission. Pause writers
during changes, including rollback. Legacy writers lack this check.
