# Phase 6 independent QA · 2026-12-23

**G5 QA passes for [EH1–EH4](../plans/enterprise-hardening.md)** at
`c07fc036b8b2aeb2ee3df310d91c1fcac51befc6` against `c5eb3cb`.
The README was excluded. Two runs used fresh local PostgreSQL 17.12
clusters, synthetic identities, loopback NATS and Python 3.12.16.

| Check | Observed result |
| --- | --- |
| EH1 | After commit, reads, writes and an incoming transfer failed. Existing records stayed intact. The same login updated the same key in another workspace. |
| EH2 | A fresh client recovered version 2 without a notice. The former owner could not advance it. All three versions matched the expected actors and owners. |
| EH3 | Both endpoints rejected lone surrogates in nested keys and values. Supplementary characters survived a mutual TLS round trip. |
| EH4 | A physical standby reported blockers for unconfirmed fencing, missing or incorrect receipts and replay below target. With complete evidence it remained in recovery. |

The harness enabled `MAPLE_TEST_POSTGRES=1` and `MAPLE_TEST_HARNESS_DRILL=1`
and supplied the private socket and broker URL. The second run used
`-v` in place of `-q`. Output excerpts follow.

```sh
python -m pytest tests/broker/test_secure_nats.py tests/durable/test_coordination.py tests/durable/test_readiness.py tests/durable/test_enterprise_access.py tests/durable/test_secure_handoff.py -q -o addopts= -rs --tb=short
```

```text
41 passed in 1.87s
============================== 41 passed in 1.71s ==============================
```

No failures or skips. pytest-asyncio warned that
`asyncio_default_fixture_loop_scope` is unset. This focused run leaves
in-flight revocation, independent-host failover, full regression, security
sign-off and promotion checks separate.
