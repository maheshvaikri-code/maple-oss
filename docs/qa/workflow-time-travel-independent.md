# Independent workflow time travel verification

QA Engineer · 2026-12-30 · G5 · Class L

Reviewed `b32fb75f..347aa81f` against the [brief](../briefs/workflow-time-travel.md) and [plan](../plans/workflow-time-travel.md). The initial checkout was clean at `347aa81f5580f6d2270590a39a9fe08ef74c374f`. All execution used synthetic data, disposable local PostgreSQL, and test doubles for inference. Security review and the repository-wide suite are separate.

## Acceptance checks

| Brief | Executed evidence | Initial result |
| --- | --- | --- |
| 1 | Ran the published pricing example and quote workflow. Replayed and reran all four quote frames, resumed each branch with a Unicode answer and round-tripped all eight new segments. Engine tests exercised nested interruptions, parallel steps, conditional routing and sibling isolation. | Pass |
| 2 | Registration, unauthorized substitution, one loopback request on substitution plus retry, and one failed factory invocation across two requests. | Pass for synthetic cases |
| 3 | TLS trust rejection, process competition and fresh reader, conflicting reservations, stale digest, pending key and tenant isolation. | Pass on loopback |
| 4 | Sanitization, resealed malformed documents, tenant mismatch, oversized fields, import execution denial and extra fan-out probes below. | Fail on impossible fan-out |
| 5 | Hold, expiry, archive visibility, restore, simultaneous sweeps, transactional rollback and damaged evidence. | Pass |
| 6 | Inspected the [matrix and reproduction commands](workflow-time-travel.md), ran MAPLE's reference sequence, confirmed explicit scope limits. | Pass for documentation. Did not rerun the separate LangGraph environment. |

## Initial execution

```text
$ python -V
Python 3.12.16
$ python -m pytest -o addopts= -q tests/test_*timeline*.py
78 passed in 7.29s
```

Pytest also emitted a deprecation warning about the unset asyncio fixture loop scope. The published pricing snippet printed

```text
{'units': 2, 'amount': 20}
['amount', 'tax']
```

Independent checks covered reversed history and the journal payload byte boundary with a compact single-string JSON object.

```text
reverse rejected History is not a contiguous ordered segment
4194303 accepted
4194304 accepted
4194305 rejected
```

## QA-1 · Medium · Inconsistent imported evidence

After an ordinary first step, the cumulative node budget allowed a second step to exceed the native 64-branch limit. Repeated branches within a single step also passed. A public export and import of a synthetic quote recorded 67 total nodes in two steps. This affects inspection integrity. Imports remained non-executable.

```python
from tests.test_timeline_history import _history, _FIELDS, sanitize, parse

for extra in (["add"], ["branch", "branch"], *[[f"b{i}" for i in range(n)] for n in [63, 64, 65]]):
    f = _history()
    f[-1]["completed_nodes"] += extra
    try:
        parse("east", sanitize("east", "batch", f, _FIELDS), _FIELDS)
    except ValueError:
        print(extra[:2], len(extra), "rejected")
    else:
        print(extra[:2], len(extra), "accepted")
```

Observed on the initial candidate

```text
['add'] 1 accepted
['branch', 'branch'] 2 accepted
['b0', 'b1'] 63 accepted
['b0', 'b1'] 64 accepted
['b0', 'b1'] 65 accepted
```

Initial QA verdict **return to G3**. Enforce the per-step limit and uniqueness on each committed step, preserving loops across steps.

## Reverification at `563d387c`

The changed source and test file hashes matched before and after the run. The original reproducer now rejects all five cases because the final frame also lacked the required fan-in join. With `f[-1].update(next_node="join", status="running")` immediately before the try block, the same probe printed

```text
['add'] 1 rejected
['branch', 'branch'] 2 rejected
['b0', 'b1'] 63 accepted
['b0', 'b1'] 64 accepted
['b0', 'b1'] 65 rejected
```

The new tests cover invalid parallel commits in both native and resealed histories and a valid full-width step. The refreshed suite also exercises a synthetic HTTP 503 with one request across two attempts.

```text
$ python -m pytest -o addopts= -q tests/test_*timeline*.py
86 passed in 7.66s
```

**QA-1 resolved. Targeted QA passes.** Full regression and security sign-off remain separate. No live model, external service or multi-host deployment was exercised.
