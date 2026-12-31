# G4 review of Workflow Time Travel

Code Reviewer · 2026-12-30 · `b32fb75f..347aa81f` · [Brief](../briefs/workflow-time-travel.md) · [Plan](../plans/workflow-time-travel.md)

**G4 passed at `563d387c` after recheck.** The journal, opt-in API, import isolation, lifecycle operations, synthetic lab and comparison documentation match the planned scope. Two additional local probes exposed gaps in branching and validation.

| Severity | Location | Finding and recommended fix | Resolution |
| --- | --- | --- | --- |
| BLOCKER | `maple/timetravel/_engine.py:126` | An edit to an explicitly rerouted seed uses the last executed node as its route source. This can silently skip a successor. Retain the effective route source through subsequent seeds and unchanged reruns until a step commits. Test a second fork with an unrelated edit. | Fixed at `563d387c` |
| MAJOR | `maple/timetravel/_history.py:122` | An aggregate node count bound allows more than 64 parallel branches in a single committed step. Check the new suffix per step for the native limit, unique names and a distinct pending join for fan-out. Cover export and parsing of a document with a recomputed checksum. | Fixed at `563d387c` |

## Initial evidence at `347aa81f`

Local disposable PostgreSQL, synthetic handlers and a test HTTP server only. No live model or external service.

```text
$ python -m pytest -q tests/test_timeline_{engine,history,store,network}.py tests/test_workflow_timeline.py
============================= 78 passed in 11.10s ==============================
```

The first probe uses the routing fixture. The seed selects right. The subsequent edit immediately finishes with left still in state.

```python
from tests.test_timeline_engine import _route
from maple.timetravel._engine import execute
a=execute(_route([]),'first',initial={'way':'a'})
b=execute(_route([]),'sib',checkpoint=a[-1],changes={'way':'b'},as_node='choose')
c=execute(_route([]),'nested',checkpoint=b[0],changes={'tags':['added']})
for f in (b,c): print([(p['completed_nodes'],p['next_node'],p['state']) for p in f])
```

```text
[(['choose', 'left'], 'right', {'way': 'b', 'last': 'left'}), (['choose', 'left', 'right'], None, {'way': 'b', 'last': 'right'})]
[(['choose', 'left'], None, {'way': 'b', 'last': 'left', 'tags': ['added']})]
```

The second probe records the number of completed nodes across three successive frames.

```python
from tests.test_timeline_history import _history,_FIELDS
from maple.timetravel._history import sanitize,parse
frames=_history()
frames[2]['completed_nodes'] += [f'b{i}' for i in range(65)]
raw=sanitize('east','batch',frames,_FIELDS)
print([len(x['completed_nodes']) for x in parse('east',raw,_FIELDS)['frames']])
```

```text
[0, 1, 67]
```

## Recheck at `563d387c`

Both original probes above were rerun. The second fork executes right and keeps the tags edit. Export now rejects the oversized step. The regression suite also exercises an intervening rerun, resealed imports, duplicate branches, invalid joins and the valid 64-branch boundary.

```text
[(['choose', 'left'], 'right', {'way': 'b', 'last': 'left'}), (['choose', 'left', 'right'], None, {'way': 'b', 'last': 'right'})]
[(['choose', 'left'], 'right', {'way': 'b', 'last': 'left', 'tags': ['added']}), (['choose', 'left', 'right'], None, {'way': 'b', 'last': 'right', 'tags': ['added']})]
ValueError: Inconsistent committed step
$ python -m pytest -q -o addopts= tests/test_timeline_engine.py tests/test_timeline_history.py
....................................................................     [100%]
68 passed in 0.07s
```
