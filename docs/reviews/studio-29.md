# Studio 29 G4 code review

Code Reviewer · 2026-12-27 · `539a171..1d9276a` · [Brief](../briefs/studio-29.md) · [Plan](../plans/studio-29.md)

## Findings

**[BLOCKER] 1 · Fixed in `45b5e23` · tests/_studio_submissions.py lines 21–53 at `8e595cc`.** The synthetic profile checks each node in isolation. A conditional branch can start a parallel fork, although the Builder emits a direct chain and Routes emits one conditional or one fork. A valid digest therefore admits a graph outside the agreed authoring profiles. Validate the entire shape before inserting a proposal. Test that rejection leaves the queue empty and preserve the three positive cases.

I reproduced the issue with the existing test helpers in a disposable process.

```python
import json
from tests.test_studio_submissions import _source,_draft,_TEXT,Submissions
g=json.loads(_TEXT)
g['state']={'choice':'string'}
g['nodes']={'check':{'select':'choice','writes':['choice'],'routes':{'green':'split','red':'end'}},'split':{'fork':['a','b'],'join':'end'},'a':{},'b':{},'end':{'next':'__end__'}}
q=Submissions('org','west','x')
print(q.request(_source('author'),_draft(json.dumps(g))))
```

```text
{'state': 'pending', 'sha256': '37eeab405e1019f516239feee74b25290d092b9981ea9632d5c3040062012b24'}
```

## Scope and evidence

The diff keeps incident reads scoped by workspace and matches durable revisions. Trend tests cover range endpoints, missing coverage, retention and large totals. Policy lookup includes release and kind, and conflicts suppress the owner. The disposable queue consumes approval before execution and rejects competing decisions. The private browser tests cover separate role sessions, keyboard focus return, refusal and replay. I inspected 32 screenshot previews across four views, both themes, widths 360, 1280 and 1440, and 200% CSS zoom at 1280. The guide and changelog in `91312b1` describe the required reporting grants, synthetic execution and limits of credential custody.

```text
$ python -m tools.design_references
26 design references verified
$ MAPLE_TEST_POSTGRES=1 pytest -o addopts= -q tests/test_studio_{trends,incidents,extensions,submissions}.py
....................................                                     [100%]
36 passed in 1.61s
$ cd apps/maple-web && node tests/studio-operations29.mjs
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
```

The first pytest run without the PostgreSQL opt-in reported `35 passed, 1 skipped in 0.19s`. The second run enabled the local cluster. Both emitted a pytest-asyncio warning about the default fixture loop scope.

## Recheck at `45b5e23`

The builder now compares every node and state definition against the selected editor profile at submission and again before dispatch. The regression cases exposed three incorrect admissions in the original build.

```text
$ pytest -o addopts= -q tests/test_studio_submissions.py -k only_editor --tb=no
FFF.                                                                     [100%]
=========================== short test summary info ============================
FAILED tests/test_studio_submissions.py::test_only_editor_graph_shapes_are_admitted[hybrid]
FAILED tests/test_studio_submissions.py::test_only_editor_graph_shapes_are_admitted[one-route]
FAILED tests/test_studio_submissions.py::test_only_editor_graph_shapes_are_admitted[duplicate-target]
3 failed, 1 passed, 8 deselected in 0.05s
```

Rerunning the original hybrid proposal after the fix and printing the exception type, message and queue produced the following result.

```text
ValueError Use a Builder or Routes definition {'items': []}
```

I repeated the focused suite and integrated browser walkthrough after the fix.

```text
$ MAPLE_TEST_POSTGRES=1 pytest -o addopts= -q tests/test_studio_{trends,incidents,extensions,submissions}.py
........................................                                 [100%]
40 passed in 1.41s
$ node apps/maple-web/tests/studio-operations29.mjs
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
```

## Follow-up review through `1d9276a`

Reviewed the status and monitoring accents and the parallel editor limit. The shared mapping uses a neutral fallback and retains status text. Comparison keeps exact signed differences, suppresses partial or missing values, and distinguishes favorable changes from workload and spend. The parallel editor preserves conditional paths when the new selection exceeds eight branches. The governance walkthrough exercises that switch, checks the ninth value and verifies that review stays disabled.

Inspected Chrome previews of Run history, Comparison and Routes in both themes at 360, 1280 and 1440 pixels and at 200% CSS zoom. Also reviewed desktop previews for incidents, trends, extensions, submissions, distributed operations and the timeline. The measured contrast below covers run-history status labels.

```text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/studio-operations29.mjs
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
$ node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
```

## Verdict

Pass G4. No open blockers or major findings.
