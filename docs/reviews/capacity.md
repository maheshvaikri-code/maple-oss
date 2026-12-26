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
