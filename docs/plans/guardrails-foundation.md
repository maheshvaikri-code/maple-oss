# Phase 1 contracts
One private implementation package in maple/autonomy/_stage_policy.py with tests/autonomy/test_stage_policy.py. No public exports. Version 1 JSON accepts exactly schema, tenant, revision, stages and rules. Each rule declares an id, stage, optional target, effect (deny or require_approval) and optional when object containing key, op (eq, gt or gte) and value. Cap policies at 64 KiB, 128 rules and 128 character identifiers. No executable expressions, arbitrary callbacks or automatic redaction. Reject unrecognized stages, duplicate rule IDs, repeated stage names and invalid facts.

Test the synthetic invoice path, stage/target scope, strict integer comparisons, decision ordering, missing facts, invalid policy, deadline and stale revision. No automatic enforcement claim. Future stages wire sync and async dispatch, graph transitions, approval and durable recovery separately. Independent review precedes any public integration.

Baseline on 7783d26, macOS Python 3.12. Selected agent, contract, workflow, replay and graph tests excluding PostgreSQL-marked durable cases.

```text
105 passed, 3 deselected in 0.21s
```
