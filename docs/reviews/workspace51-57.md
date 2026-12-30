# Workspace 51–57 code review

Code Reviewer · G4 · 2026-12-30 · `24e6deba..1dda1eda`

Reviewed the diff against the [brief](../briefs/workspace51-57.md), [approved scope](../plans/workspace51-57.md) and [ADR 264](../adr/264-workspace-operations.md).

## Findings at 1dda1eda

| Severity | Location | Finding | Required change |
|---|---|---|---|
| BLOCKER | `tools/_workspace_operations.py:205–221` | A failed Core submission missing required history can close a valid Workspace reservation that collided on the same submission ID. The check matches only a subset of the payload. | Validate the complete incident against the locked Workspace history and pending reservation. Reject malformed inputs before writing a receipt. Test that the reservation and evidence survive. |

In a new synthetic socket lab I submitted an offline handbook request directly through DurableClient with all required fields except history. After the real router exhausted its attempts, I submitted the same actor, thread, run and question through Enterprise.work. Admission left a valid reservation because Core rejected the mismatched payload. I attempted closure with the correct operator and exact revision. Before and After indicate the presence of the pending reservation.

```text
Router validation: invalid workspace input
Admission: Conflict
Before: True
Closure: failed
After: False
```

## Scope and checks

The closure transaction takes the tenant lock before locking the durable run. I checked the policy, operator digest, stale revision, concurrent attempts, active lease guard, receipt immutability and admission trigger. The uncertainty test uses a local stub and observes one invocation. The operator exercise leaves the Core outcome unchanged. The gateway edit maps closed submissions to HTTP conflict.

Routing and recall use fixed handbook operations and a private snapshot across CLI processes. Quality reports separate evidence, scoring and unavailable token totals. Graph inspection projects pinned stage names and event kinds. The scale trial checks replay across two listeners, tenant-specific answers under colliding identifiers and aggregate failures. Its published limitations include cumulative failure counts, fixed order and small samples. I found no further blockers in these areas. The operator guide and changelog are outside the reviewed revision.

`git diff --check 24e6deba..1dda1eda` exited silently. I ran `python -m pytest -q tests/test_workspace_{operations,quality,routes,scale}.py` locally. Pytest warned about the unset asyncio fixture loop scope. Excerpts follow.

```text
collected 46 items

tests/test_workspace_operations.py ...                                   [  6%]
tests/test_workspace_quality.py ............                             [ 32%]
tests/test_workspace_routes.py ................                          [ 67%]
tests/test_workspace_scale.py ...............                            [100%]
============================= 46 passed in 19.22s ==============================
```

## Verdict

Return to G3 for the malformed-incident regression and fix.
