# Distributed operations retrospective • 27 December 2026

Class L, G0–G7. Private preview only. The [final regression](../qa/studio-distributed.md) took 318.62 seconds. G4 and G5 returned three issues to build. Independent probes verified the corrections before [scope acceptance](../reviews/studio-distributed-scope.md).

## Keep

Separate the monitored site window from longer local verification. A local import was unavailable during rehearsal, so the trial preserved timestamped synthetic frames and verified channel assertions independently. The offline replay used the final strict decoder. This distinction matters because the remote clients did not run the full collector.

## Corrections

- A database login that could read the tables could also hold administrative grants. Positive tests verified the returned counts. They did not establish least privilege. The collector now selects dedicated reporting credentials and validates privileges within read-only transactions. Keep owner, operator and worker rejection cases.
- A caller could read wall time before blocking on another writer. Lock acquisition order differed from timestamp order. Clock rollback protection treated a valid poll as a regression. Live queue clients now obtain time after acquiring the write lock. Keep concurrent UI and dispatcher coverage alongside deterministic expiry tests.
- Queue ownership originally followed the configuration across a restored journal. That let a pre-restore retry request outlive a recovery boundary. Include the local file instance in receiver binding. Test fresh storage and require separate operator reconciliation of old receipts.

Receiver deduplication, external supervision, independent witness custody and time synchronization are operational dependencies. No doctrine changes, production action or risk waiver.
