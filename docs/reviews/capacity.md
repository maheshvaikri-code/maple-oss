# G4 code review · Capacity · c45b2a2..beed5f0

Code Reviewer · 2026-12-26 · [Brief](../briefs/capacity.md) · [Plan](../plans/capacity.md)

## Findings

**[MAJOR] Resolved in beed5f0 · original finding at 8361aa2 · maple/task_management/task_queue.py lines 187–226 and 332–348.**
Submission accepts a string subclass without a hash. Cache invalidation raises after the queue stores the task, leaving an unreachable queued record. A filter subclass can also override `encode` to defeat the 256-byte limit because conversion to a plain string happens after validation. Use `str.__str__` on each string input before checking its content, storing it or using it as a key. Add regression tests for both cases.

Independent probe in the same Python environment as the tests

```python
from maple.task_management.task_queue import TaskQueue, TaskPriority
class Name(str):
    __hash__ = None
class Filter(str):
    def encode(self, *args): return b'x'
queue=TaskQueue(1)
queue.start()
try: queue.submit_task(Name("work"), {})
except Exception as e: print(type(e).__name__, e)
print(len(queue.tasks),queue._queued_count)
queue.get_next_task([],0,[Filter('a'*5000)])
print(len(next(iter(queue.priority_queues[TaskPriority.NORMAL].absent_types))))
queue.stop()
```

```text
TypeError unhashable type: 'Name'
1 0
5000
```

## Scope and evidence

Checked priority and retry ordering, cancellation accounting, filtered wakeups, shared tenant weights and health cleanup, session ownership, commit uncertainty, worker shutdown, burst assertions and CI evidence requirements. Private entry points preserve public signatures. The central lab owns PostgreSQL execution, full-suite verification and the final benchmark and rollback record.

```console
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q -m 'not durable' tests/task_management/test_queue_{capacity,budget}.py tests/operations/test_tenant_capacity.py tests/durable/test_connection_capacity.py tests/test_engineering_evidence.py
....................................................................     [100%]
68 passed, 2 deselected in 3.55s
```

Pytest also warned about the unset asyncio fixture loop scope. The two deselected tests require PostgreSQL.

## Verdict

The follow-up normalizes both input paths before content validation and hashing. The new regression covers the original unhashable submission, a warmed miss, successful filtered dispatch, and the 256-byte boundary with a misleading encoder.

```console
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/task_management/test_queue_{capacity,budget}.py
...........                                                              [100%]
11 passed in 0.03s
```

**Pass G4 for local engineering at beed5f0.** No remaining blockers or major findings. G5 retains responsibility for live database evidence.

## Approved public options · beed5f0..18a1fd6

**Pass G4 for local engineering.** Both keyword-only options default to None. The public Boundary constructor accepts shared TenantCapacity instances, validates invalid objects and preserves normal admission without a limit. The public run_pool registers session cleanup before entering workers, so withdrawal completes before disposal. The burst now calls run_pool with connection_limit directly in both modes. PostgreSQL execution remains with the central lab.

```console
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/operations/test_tenant_capacity.py tests/durable/test_capacity_burst.py::test_public_pool_refuses_invalid_limit
...............                                                          [100%]
15 passed in 0.09s
```

**[NIT]** At maple/operations/runtime.py line 278, the interim private factory has only a test caller after public wiring. Consider retiring it and testing the same invalid inputs through the public constructor, with None explicitly exercising the default.

## Final implementation delta · 18a1fd6..d9989a6

**Pass G4.** The private factory nit is resolved. Tests directly cover invalid public inputs, omission and explicit None. Checked operator limits, recovery, rollback and the changelog against the implementation. Ran the first Python block from docs/capacity.md verbatim in the same environment. The linked docs/qa/capacity.md is a pending central G5 artifact at this revision.

```console
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/operations/test_tenant_capacity.py
...............                                                          [100%]
15 passed in 0.09s
$ /tmp/maple-durable-1223/env/bin/python - <<'PY'
from pathlib import Path
exec(Path('docs/capacity.md').read_text().split('```python')[1].split('```')[0])
print("tenant example passed")
PY
tenant example passed
```
