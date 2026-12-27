# Phase 23 • Resident pool recovery

Use this private drill to distinguish a lost [gateway](studio-lifecycle.md) from a lost PostgreSQL writer. Each scenario creates fresh PostgreSQL 17 clusters, two workers and two batches of six square computations. Run only on a trusted, unprivileged POSIX account with Python 3.12, the durable extra and PostgreSQL 17 server tools on PATH. The drill ignores existing database connection settings.

## Run from a pinned source tree

Start at the repository root with an activated environment. The build uses committed files. A dirty checkout can change the verifier itself, so use a trusted copy. This example builds and checks a local archive. For transfers, send the expected digest and revision through an independently authenticated channel and run a separately trusted verifier on the receiving host.

```sh
set -eu
lab=$(mktemp -d)
revision=$(git rev-parse HEAD)
digest=$(python -I tools/studio_artifact.py build "$revision" "$lab/source.tar")
python -I tools/studio_artifact.py verify "$lab/source.tar" "$digest" "$revision" "$lab/source"
(cd "$lab/source" && PYTHONPATH="$PWD" python -B -m tools.studio_recovery_drill)
```

The uncompressed tar limit is 64 MiB. The verifier checks the bytes before extraction, checks the Git revision comment and refuses unexpected paths, duplicate entries, links, devices and existing output locations. Keep the source archive and its digest with the test record. This is a source snapshot. The Python interpreter, database binaries and installed dependencies remain host prerequisites. A digest cannot establish provenance by itself.

## Failure sequence

```mermaid
sequenceDiagram
    participant A as Gateway A
    participant W as Isolated worker
    participant P as Original writer
    participant S as Synchronous standby
    participant B as Gateway B
    A->>P: Claim and authorize job
    P->>S: Replicate reservation
    A->>W: Request square through MAPLE
    W-->>A: Verified answer
    Note over A: Exit before recording completion
    Note over P,S: Quiesce and compare replay and all five tables
    Note over P: Stop writer and move its storage offline
    Note over S: Recheck parity and promote
    B->>S: Acquire after expiry
    B->>W: Retry abandoned work on alternate worker
    B->>S: Settle and drain remaining jobs
    A--xS: Supervisor probes stale settlement
```

| Mode | Fault and expected result |
|---|---|
| gateway | Original process exits after verification. Its replacement waits for the five-second lease to expire. Epoch 2 completes 12 jobs with one retry on the other worker. No database promotion. |
| writer | The same gateway holds the verified answer while the primary stops. It renews its 30-second lease at epoch 1 on the promoted database. All 12 finish without a retry. |
| combined | Lose both the gateway and the writer. The new process uses the promoted authority. Epoch 2 completes 12 jobs with one retry and rejects late settlement. |

Every run replays both batch submissions to check duplicate suppression and rejects a pending rotation through an independent reviewer identity. Expect three administrative events, no outstanding jobs, no failed jobs and a released lease. The elapsed field measures the interval through drainage, starting after simulated gateway exit or just before dispatch in writer mode. It is not a production recovery objective.

## Safety and withdrawal

The supervisor owns both clusters and worker pipes. MAPLE agents run inside the gateway. Fixed worker interpreters start isolated from user packages with no inherited credentials. Each has a 45-second alarm, a five-second CPU budget, at most 32 descriptors and no regular file growth or core dumps. The local workers still share the OS account. Treat them as trusted code. Never run arbitrary user programs or irreversible jobs through the drill. One result can be executed twice.

Stop on lost synchronization, uncertain shutdown, mismatched rows, stale acceptance or unexpected worker output. Promotion is single-use and requires a quiescent lab. The local storage move does not fence another machine or a privileged operator. On normal exit both clusters stop and disposable storage is removed. On uncertain shutdown inspect the private lab before cleanup. Never restart the original timeline. Remove the drill from use by returning to c6c73cf. No production schema migration or installed service is involved.

See [verification and limitations](qa/studio-recovery.md) for the exact build and site coverage.
