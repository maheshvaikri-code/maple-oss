# G4 supply-chain review · b056bde..23b925b

Code Reviewer · 2026-12-26 · [Brief](../briefs/supply-chain.md) · [Plan](../plans/supply-chain.md)

**Return to build.** Reviewed the Git range, archive scans, lock inventory, scanner evidence and four workflow diffs. Operator guidance and changelog are pending separately.

- **[BLOCKER] Open** — `tools/check_web_audit.py:66` and `tools/lock_inventory.py:83`. The inventory reads package-lock.json, but npm prefers npm-shrinkwrap.json when both exist. Equal counts cannot identify a different graph. Reject alternate shrinkwrap paths before inventory and audit, including dangling symlinks. Add tests proving npm never launches.
- **[MAJOR] Open** — `tools/check_python_reports.py:40`. File keys alone pass as Bandit coverage. Require per-file metric objects and nonnegative integer severity counts, reconcile against findings and totals, and test null entries and booleans.

## Local evidence

Offline npm Arborist `loadVirtual()` with a second lock changing TypeScript from 5.9.3 to 5.9.2 printed the selected file, dependency count and version.

```text
npm-shrinkwrap.json 4 5.9.2
```

Calling `bandit()` with null metrics for every source file, false for each severity total, empty errors and results, and status 0 printed

```text
Bandit covered 224 files with 0 low findings.
```

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/test_{check_secrets,distribution_secrets,lock_inventory,python_reports,supply_chain_workflow,web_audit}.py
........................................................................ [ 68%]
.................................                                        [100%]
105 passed in 1.15s
```

## Recheck · b056bde..c1c6110

**G4 pass for the changed controls.** Both findings closed at c1c6110. Reviewed the README, changelog and operator guide at fa6e4e7 against the code, including scan boundaries, rotation, rollback and release limits. No hosted or advisory checks ran in this review.

Repeated the same-size alternate lock and malformed Bandit probes. Both lock consumers stopped before npm, and the Bandit validator rejected the report.

```text
Inventory failed. Check lockfiles and Web manifest.
Unexpected npm configuration or alternate lock.
Malformed Bandit report rejected
inventory 1 audit 1 npm calls 0
```

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/test_{check_secrets,distribution_secrets,lock_inventory,python_reports,supply_chain_workflow,web_audit}.py
........................................................................ [ 61%]
.............................................                            [100%]
117 passed in 1.59s
```

The earlier full run started at 23b925b and overlapped the correction commits. It included live NATS tests. G5 must qualify the corrected revision separately.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts=
FAILED tests/broker/test_broker_conformance.py::TestLifecycle::test_connect_is_idempotent[nats]
FAILED tests/broker/test_broker_conformance.py::TestDelivery::test_a_subscribed_handler_receives_its_message[nats]
FAILED tests/broker/test_broker_conformance.py::TestUndeliverableReporting::test_a_message_with_no_handler_is_counted[nats]
FAILED tests/broker/test_broker_conformance.py::TestUndeliverableReporting::test_the_dead_letter_hook_receives_it[nats]
=========== 4 failed, 5202 passed, 194 skipped in 481.19s (0:08:01) ============
```

The prior run logged the local service failure.

```text
ERROR    maple.broker.nats_broker:nats_broker.py:252 NATS connection error: {'errorType': 'NATS_CONNECTION_ERROR', 'message': 'Failed to connect to NATS: NoServersError', 'details': {'servers': ['nats://127.0.0.1:4222']}}
```

## G4 correction review · c1c6110..35204e4

**Pass.** Only the real broker backpressure test changed. The delivery callback signals entry and waits with a timeout while the producer fills three slots. The test checks three successes, 37 QUEUE_FULL errors and exactly 37 exported refusals. It retains the original counter, label and exposition checks. Cleanup releases the worker and clears the callback before shutdown.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/monitoring/test_metrics.py
........................................................................ [ 75%]
........................                                                 [100%]
96 passed in 0.38s
```
