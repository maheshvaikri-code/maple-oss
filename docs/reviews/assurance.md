# Phase 8 recovery assurance review

**G4 PASS for the implementation at 956fe5c..9cf790c.** Code Reviewer, 2026-12-26. Reviewed the disk diff against the [brief](../briefs/assurance.md), [plan](../plans/assurance.md) and [ADR 226](../adr/226-assurance.md).

## Scope and findings

No blocking or major findings. The restore path checks both copies before startup and checks the workspace pin and receipt ledger before dispatch. The controller checks candidate receipts before promotion. Both replacement nodes must agree on receipts and both results. The partition and wire controls check stale writes, delivery keys and task counts. The rolling probes verify worker source, live registrations, claim history, results and receipt replay through both transitions. Availability evidence covers those sampled requests only.

The aggregate requires six ordered scenarios, exact integer counters and positive elapsed measurements within the inclusive budget. The durable workflow retains the existing drills and adds the aggregate. The upgrade markers follow successful child exits. No public runtime or dependency changes appear in the diff.

**[MINOR] Documentation pending at 9cf790c.** Complete the operator guide, qualification history and CHANGELOG entry before release. Include timing boundaries, the rolling probe's stricter 15-second deadline, retained private lab directories, rollback and the limits of the controlled receipt window.

## Independent execution

```text
$ git rev-parse --short HEAD
9cf790c
$ git diff --check 956fe5c..9cf790c
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/durable/test_assurance*.py
.........................................................                [100%]
57 passed in 0.12s
```

Pytest also emitted a deprecation warning for unset `asyncio_default_fixture_loop_scope`. This review ran the targeted offline suite only. G5 owns live PostgreSQL qualification, security review and full regression evidence.
