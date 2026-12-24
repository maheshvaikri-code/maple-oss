# MAPLE three-host qualification kit

This kit separates the client, worker and database so a workflow can
cross process and machine boundaries. Start with disposable local data.
A passing local rehearsal leaves the independent site test outstanding.

## Local rehearsal

Use a non-root account on macOS or Linux with PostgreSQL 17 tools on PATH.
Verify the ZIP against its release record. In the extracted kit use a new
Python 3.12 virtual environment. Keep production settings out of the shell.

```sh
set -eu
umask 077
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl pg8000 pytest pytest-asyncio
mkdir verification
tar -xzf source.tar.gz -C verification tests tools examples pyproject.toml
cd verification
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -q -o addopts= -rs tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_identity_drill.py tests/durable/test_enterprise_recovery.py tests/durable/test_site_handoff.py
```

Require all tests to pass with no skips. This rehearsal creates private
temporary PostgreSQL clusters. It stops only the disposable instances.
The handoff test accepts a run before stopping the writer, checks an
incomplete ledger and a matching ledger, promotes the lab peer and
finishes the original task. A second client process verifies and replays
the original identity. Other tests cover stale evidence and login changes.

## Proposed site assignment

| Host | Responsibilities | Evidence |
| --- | --- | --- |
| Mac | Observer and synthetic submitter | Original acknowledgements, fixture version, independent clock and protected pins |
| Local Linux | Primary database for the initial timeline | Cluster identity, flush position, synchronous peer, independent stop confirmation |
| Cloud Linux KVM | Physical standby, then isolated promotion candidate | Receive and replay positions, new timeline and recovered result |

Run the worker process separately from the observer. Before a fault test,
use a distinct exercise to prove a worker on the KVM can reach the initial
primary. During the planned handoff keep all workers stopped until the
new writer is verified. The Mac is a lab witness and shares a failure
domain with any local resources on the same power or network.

## Before access

Use two dedicated, non-root SSH aliases configured locally with verified
host keys. Keep keys, passwords and tokens outside chat and source control.
The aliases and the scope of the isolated lab are sufficient for the first
read-only inventory. Never forward an SSH agent to a test host. A login
does not imply authority to modify shared databases or network policy.
Do not expose database or broker ports to the public internet.

## Execution order

1. Inventory OS, CPU, free storage, time sync, private reachability and
   existing services before installing anything. Agree a disposable data
   root and dedicated service identities. Preserve existing installations.
2. Verify the same archive on every host. Use the [offline preflight](site-preflight.md)
   from each extracted verification directory with the wheel one level up.
   Retain the expected digest separately. Generate a fresh exercise ID
   per trial. Transfer reports through authenticated channels and validate
   them on the observer. Any failure or missing report blocks staging.
3. Independently confirm the two Linux hosts can run compatible PostgreSQL
   physical replication, including CPU layout, server builds, locales,
   data checksums and extensions. Configure private verified TLS and
   restricted credentials. Verify both endpoints, replication and the
   infrastructure fence independently. Do not copy the local trust rules.
4. Use [site workflow commands](site-workflow.md) in a dedicated synthetic
   workspace. Capture the receipt on the Mac before fault injection.
   Keep its run and task IDs outside both databases. Run a normal trial
   first. Start a fresh exercise for the handoff and leave it queued.
5. Follow the [separate-host rehearsal](identity-drill.md) and
   [standby checks](durable-readiness.md). Freeze admission. Record the
   last durable write position and all prior receipts across the database.
   Verify replay and positive infrastructure fencing. A lost SSH session
   or network partition alone cannot authorize promotion. Stop for the
   incident lead's decision if any evidence is uncertain.
6. After authorized promotion, check the new timeline and reconcile
   [independent evidence](enterprise-reconciliation.md). Admit only the
   designated synthetic worker for the queued task. Verify the result,
   replay the same submission and verify again. Require one accepted run
   and one task for its ID. Preserve the old primary offline.
7. Validate the [audit archive](audit-archive.md) on a separately
   administered filesystem. Confirm continuity from the previous
   sequence and independently retained terminal position. Exercise a
   failed publication and a hold on synthetic data before accepting the
   storage path. Record the restriction if storage shares a failure domain.

## Acceptance and rollback

Record UTC times and monotonic elapsed durations at the observer for
acknowledgement, admission freeze, confirmed fence, promotion, successful
verification and restored redundancy. Count missing and conflicting
acknowledgements separately. A successful synthetic trial requires zero
of each, refusal of retired credentials, a verified result for every
accepted ID and no unexplained audit gaps. Report observed intervals
without inferring an availability guarantee.

On error keep workers stopped, quarantine conflicting evidence, preserve
both timelines and escalate to the owner. Never restart the former
writer on its old timeline. Rebuild redundancy under an approved
procedure before considering reopening. Retiring the tools requires
no migration or deletion. The 24-hour full-rate soak is a separate test.
