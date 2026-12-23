# Distributed hardening code review

G4 · Code Reviewer · 2026-12-23 · [Brief](../briefs/distributed-hardening.md) · [Plan](../plans/distributed-hardening.md)

Reviewed the diff from `98b90fc` through `2be1053` plus the monitoring, handoff and durable CI changes on disk. Excluded the unrelated README edit.

## Finding and resolution

**BLOCKER, resolved locally** · `tests/durable/test_secure_handoff.py:27` required a broker in the PostgreSQL job. The original job provisioned neither the NATS executable nor its Python client and rejected every skipped test. The revised `.github/workflows/durable.yml` provisions both with pinned hashes and keeps the skip guard. The new workflow test checks the prerequisites. I compared the local downloads with both pins and verified the archive member path. The Linux hosted job remains unverified.

## Evidence

I ran the focused checks in Python 3.12 with private PostgreSQL sockets, a disposable replication pair and loopback NATS. The original P1–P3 run used `bash /tmp/maple-phases.gGSUrwNT/initial`. Subsequent checks used fresh test clusters. Selected output follows. Pytest also warned that the asyncio fixture loop scope setting was unset.

```text
36 passed in 1.73s

$ python -m pytest tests/durable -o addopts= -q -rs -k secure_handoff
SKIPPED [1] tests/durable/test_secure_handoff.py:27: Put nats-server with handshake_first support on PATH
1 skipped, 197 deselected in 0.15s
```

With NATS 2.10.29 on PATH and nats-py 2.17.0 installed, I repeated the same probe and then ran the complete focused set.

```text
$ python -m pytest tests/durable -o addopts= -q -rs -k secure_handoff
1 passed, 197 deselected in 0.19s

$ python -m pytest tests/durable/test_secure_handoff.py tests/monitoring/test_distributed*.py tests/durable/test_{coordination,readiness}.py tests/broker/test_secure_nats.py -o addopts= -q -rs
59 passed in 1.82s

$ python -m pytest tests/test_ci_workflows.py tests/test_durable_workflow.py -q -o addopts= --tb=short
15 passed in 0.13s

$ shasum -a 256 nats*
e314da74a83a1d3876db8814c27eb990fe729640fd6452025b441bcede8390da  nats-server-v2.10.29-linux-amd64.tar.gz
fc7d01f68957462220d6bdce310cad1707eeb5fbd369903d84217b18ea341c0e  nats_py-2.17.0-py3-none-any.whl
```

A separate reader with the documented column grants, schema usage, function permission and lab operator grant returned these reports on an empty primary.

```text
PromotionReport(replay_lsn=None, received_lsn=None, receipts=0, blockers=('FENCE_UNCONFIRMED', 'DISPATCH_UNCONFIRMED', 'WATERMARK_MISSING', 'LEDGER_MISSING', 'NOT_STANDBY'))
RetentionReport(held=0, candidate_count=0, candidates=())
```

## Scope and verdict

**Pass G4.** Exact subjects and bilateral policy checks cover direct delivery. The existing Agent path remains unchanged. Promotion and retention queries remain advisory and read-only. The database binds participants to session identities and serializes writes via unique versions. Handoff and checkpoint compete on the same version. Monitoring validates trace identifiers and commits outcome slots with counters in one transaction. Tests exercise forged routes, standby evidence, concurrent updates, restart, duplicate reports and interrupted transactions.

G5 owns full regression, packaging and security verification. Release notes and changelog remain with the integrating agent. Local results establish no physical host fencing or soak qualification.
