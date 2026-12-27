# Enterprise merge council QA for phases 23 and 24

**QA Engineer · 2026-12-27 · PASS for local integration**
Reviewed c6c73cf through f42fb4421b09eb46f9137cb49ed6e7939b6daf19 against the [recovery](../briefs/studio-recovery.md) and [multisite](../briefs/studio-multisite.md) briefs. No blocker or flake observed. Security signs separately.

## Focused regression

Python 3.12.16 and disposable PostgreSQL 17.12 on private sockets. All eight changed test files ran in one invocation. Pytest warned that asyncio_default_fixture_loop_scope is unset.

```sh
export PYTHONPATH="$PWD" MAPLE_TEST_POSTGRES=1
python -m pytest -o addopts= -q -rA tests/test_{recovery_gateway,studio_artifact,studio_handoff}.py tests/durable/test_{regional_gateway,studio_multisite_drill,studio_recovery_drill,studio_region,studio_replica}.py
```

```text
PASSED tests/test_recovery_gateway.py::test_credential_contamination_refused
PASSED tests/test_studio_artifact.py::test_pinned_source_roundtrip
PASSED tests/test_studio_handoff.py::test_serialized_and_single_use
PASSED tests/test_studio_handoff.py::test_abrupt_exit_during_promotion
PASSED tests/durable/test_regional_gateway.py::test_handoff_rejects_wrong_or_replayed_reservations
PASSED tests/durable/test_studio_multisite_drill.py::test_missing_fence_blocks_promotion
PASSED tests/durable/test_studio_multisite_drill.py::test_archive_replaced_after_departure
PASSED tests/durable/test_studio_region.py::test_each_lifecycle_table_contributes_to_parity
PASSED tests/durable/test_studio_replica.py::test_uncertain_shutdown_refuses_promotion
PASSED tests/durable/test_studio_replica.py::test_paused_replay_refuses_promotion
58 passed in 49.98s
```

Additional cases exercised worker drain, unsafe archive members, malformed and Unicode approval IDs, interruption at every stage, wrong role, cluster, timeline and replay evidence, and altered sequence state.

## Verified source run

Two independent builds of the same revision and the subsequent archive verification yielded the same digest. The [recovery](../studio-recovery.md) and [multisite](../studio-multisite.md) commands ran from the extracted source. Gateway loss required one retry, writer loss alone required none, and the second handoff preserved generation 2 after rebuilding the standby.

```text
e44f792f571b5acd6cf4e378b58b847afaf333c83aa262daf43f598bc9f91883
{"done": 12, "drain_seconds": 5.363, "epoch": 2, "events": 3, "mode": "gateway", "promoted": false, "retried": 1}
{"done": 12, "drain_seconds": 0.575, "epoch": 1, "events": 3, "mode": "writer", "promoted": true, "retried": 0}
{"done": 12, "drain_seconds": 5.367, "epoch": 2, "events": 3, "mode": "combined", "promoted": true, "retried": 1}
{"handoffs": [["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"], ["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"]], "rebuilt": {"done": 12, "epoch": 3, "generation": 2}, "recovery": {"done": 12, "epoch": 2, "retried": 1}, "timelines": [1, 2, 3]}
```

Checked relative inline Markdown paths for existence, excluding anchors. Output gives file, references checked and missing targets.

```text
README.md 203 []
docs/studio-multisite.md 5 []
docs/studio-recovery.md 2 []
```

This vote covers the focused regression and disposable local drills. Full-suite verification is separate. The prior [phase 23](studio-recovery.md) and [phase 24](studio-multisite.md) records retain their original site and build limits. No remote run, production failover, soak or release qualification was performed here.
