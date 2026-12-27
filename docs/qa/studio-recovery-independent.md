# Independent G5 QA · Studio recovery

QA Engineer · Darwin arm64 · Python 3.12.16 · PostgreSQL 17.12 · disposable local clusters and synthetic work only.

The focused regression run covered c6c73cf through 53c047029661dc6fa86915bb2f17f874304a4ad3. The subsequent 33e256f revision changed only the README, changelog and drill guide.

```sh
MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/durable/test_studio_replica.py tests/durable/test_studio_recovery_drill.py tests/test_studio_artifact.py tests/test_recovery_gateway.py
```

```text
........................                                                 [100%]
24 passed in 23.30s
```

Pytest also warned that asyncio_default_fixture_loop_scope is unset.

| Brief | Executed checks and result |
|---|---|
| 1 | Gateway exit after verified dispatch left one running job. Replacement reached epoch 2, retried once and rejected late settlement. |
| 2 | Writer switch kept epoch 1. Combined recovery reached epoch 2. Both preserved three events. Replica tests exercised five-table parity, stopped writer storage relocation, duplicate promotion refusal, paused replay, uncertain shutdown and injected event mismatch. |
| 3 | Real gateway agents dispatched arithmetic work. A contaminated worker refused startup. A separate process ran the isolation preamble with the arithmetic loop replaced by environment and resource queries. Output follows below. |
| 4 | Two builds per revision matched an independent hashlib calculation. The verifier extracted into fresh temporary directories before executing the module. Tests rejected changed bytes, wrong revision, links, duplicate names, traversal, truncation and existing destinations. Remote qualification remains open here. |
| 5 | Inspected the README phase 23 entry and recovery guide at 33e256f, including limitations and withdrawal. The main QA report and broader README inventory are outside this focused run. |

## Additional probes

```text
env_count 0 alarm_remaining 45
CORE (0, 0)
FSIZE (0, 0)
CPU (5, 5)
NOFILE (32, 32)
```

The CLI received a one-file tar padded to each byte count with a matching digest. Rejections left no destination. The member count probe called the validator directly on archives with distinct empty files.

```text
bytes 67108863 1 invalid tar end blocks
bytes 67108864 0
bytes 67108865 1 archive exceeds 64 MiB
members 16383 accepted
members 16384 accepted
members 16385 unsafe or unsupported archive member
```

## Verified source runs

Ran `python -B -m tools.studio_recovery_drill` with working directory and PYTHONPATH set to each extracted tree. Timings are local observations.

### 53c047029661dc6fa86915bb2f17f874304a4ad3

```text
verified b334e562dfb526b6d5ee19b1868cceb3d5003ef4114f83d058cd8748ce5f1f61
{"done": 12, "drain_seconds": 5.4, "epoch": 2, "events": 3, "mode": "gateway", "promoted": false, "retried": 1}
{"done": 12, "drain_seconds": 0.597, "epoch": 1, "events": 3, "mode": "writer", "promoted": true, "retried": 0}
{"done": 12, "drain_seconds": 5.322, "epoch": 2, "events": 3, "mode": "combined", "promoted": true, "retried": 1}
```

### 33e256f32445656db79aa72266a11a1fdbd3888b

```text
verified fb8063f607adc42e8186b82783c8f2530e1be00bcab4495b5790b1d617fcc97a
{"done": 12, "drain_seconds": 5.322, "epoch": 2, "events": 3, "mode": "gateway", "promoted": false, "retried": 1}
{"done": 12, "drain_seconds": 0.563, "epoch": 1, "events": 3, "mode": "writer", "promoted": true, "retried": 0}
{"done": 12, "drain_seconds": 5.312, "epoch": 2, "events": 3, "mode": "combined", "promoted": true, "retried": 1}
```

**QA verdict** — PASS for the focused local checks. No defects observed. The Mac plus two Linux worker rehearsal remains unqualified by this report. Full regression and security sign-off require separate evidence.
