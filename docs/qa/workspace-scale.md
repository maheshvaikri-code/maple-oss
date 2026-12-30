# Workspace scale qualification · Phases 56 and 57

G3 local evidence on Darwin arm64, Python 3.12.16, pg8000 1.31.8 and PostgreSQL 17.12. The [runbook](../workspace-scale.md) gives the commands, workload and measurement boundaries. Each configuration had two loopback gateways, a new socket-only database, two tenants, ten concurrent pairs and no live model. Timing used the client monotonic performance counter. No warmup rounds were discarded.

## Observations

Three invocations of `python -m tests.workspace_scale_trial` produced the following output.

```json
{"scope": "synthetic-loopback", "rounds": 10, "results": [{"replicas": 1, "completed": 20, "failures": 0, "p50Ms": 364.18, "p95Ms": 429.68, "p99Ms": 430.69}, {"replicas": 2, "completed": 20, "failures": 0, "p50Ms": 377.27, "p95Ms": 393.74, "p99Ms": 395.46}]}
```

```json
{"scope": "synthetic-loopback", "rounds": 10, "results": [{"replicas": 1, "completed": 20, "failures": 0, "p50Ms": 364.88, "p95Ms": 384.63, "p99Ms": 384.74}, {"replicas": 2, "completed": 20, "failures": 0, "p50Ms": 256.62, "p95Ms": 311.07, "p99Ms": 312.69}]}
```

After routing and recall landed at `415ff2eb`, the comparison returned

```json
{"scope": "synthetic-loopback", "rounds": 10, "results": [{"replicas": 1, "completed": 20, "failures": 0, "p50Ms": 370.1, "p95Ms": 374.87, "p99Ms": 380.5}, {"replicas": 2, "completed": 20, "failures": 0, "p50Ms": 256.62, "p95Ms": 317.11, "p99Ms": 318.93}]}
```

The median rose on the first comparison and fell on the next two. With 20 successful samples, p99 is simply the slowest observation. The first comparison overlapped other tests. All comparisons ran the single-replica configuration first. Host load, polling intervals and fixed order can affect these results. No reliable speedup, throughput limit, production percentile, competitor ranking or multi-host resilience follows from this exercise.

## Checks

The scale, Enterprise installation and Connect installation tests ran twice. Pytest also warned that the asyncio default fixture loop scope is unset.

```text
27 passed in 6.54s
27 passed in 5.90s
```

Tests exercised bounds, partial startup cleanup, loopback restrictions, timeout accounting, corrupt outcomes and both ends of the replica range. The installed-image checks covered pinned inputs, local selection guards and restricted job configuration. Docker, kind, remote systems and cloud providers were outside this run.

For the rollback drill, a subprocess supplied Enter to the two-replica launcher, then started the original launcher and supplied Enter again. It parsed both private JSON records per launch and printed only the counts and exit status.

```text
tests.workspace_scale_lab records 2 exit 0
tests.workspace_runtime_lab records 2 exit 0
```

Black, isort, Flake8 (88 columns with E203 and W503 excluded) and mypy ran on the three new Python files. isort and Flake8 exited silently.

```text
All done! ✨ 🍰 ✨
3 files would be left unchanged.
Success: no issues found in 3 source files
```
