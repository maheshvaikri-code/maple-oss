# Web Network code review

G4 · Code Reviewer · 2026-12-30 · `3167c3c8..a0b96fad`

Reviewed the [brief](../briefs/web-network-lab.md), [integration contract](../plans/web-network-lab.md), [qualification plan](../plans/web-network-lab-qualification.md) and [ADR 269](../adr/269-web-network-lab.md).

## Verdict

Pass for the private engine, relay and host integration. No open blockers or major findings. G5 covers independent security, visual checks and full qualification. The guide and changelog were outside this diff.

## Findings

| Severity | Location | Observation | Resolution |
| --- | --- | --- | --- |
| Minor | `apps/maple-web/tests/continuity.mjs:169–172`, phase 105 | At a0b96fad both browser scripts restored connectivity before opening the saved run. The journal can reopen offline when the scripts are locally available. Studio itself needs a reachable loopback server and fresh code to sign in again. | Fixed in `132be52b`. The standalone test now asserts offline recovery. Studio reconnects for sign-in. |

## Scope and evidence

The engine reconstructs whole waves, freezes declared inputs, commits claims before invoking skills and serializes sync by run key. A failed send leaves the key available for the relay to deduplicate. The relay serializes state transitions and commits claims before callbacks. Active registration and assignment are checked at acceptance. Existing offers retain their team release. The host checks the fixture response, applies an independent review decision and filters frames against both recorded states. SDK packaging uses an explicit file list that omits Continuity.

From the repository root, pytest emitted an existing pytest-asyncio fixture-scope deprecation warning and the following result.

```text
$ PYTHONPATH="$PWD:$PWD/apps/maple-web" .venv/bin/python -m pytest -q -o addopts= apps/maple-web/tests/test_{mesh_lab,network_relay}.py tests/test_web_runtime_gate.py
.............................                                            [100%]
29 passed in 0.81s
$ cd apps/maple-web && node tests/continuity.mjs
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
```

I reran the Chrome command above at `132be52b` and observed the same PASS line with the explicit offline assertion. Before that fix, the additional probe ran from `apps/maple-web` using the reviewed line numbers. Playwright fulfilled the HTML and module requests from local fixtures.

```text
$ sed -e '169,173{ /await context.setOffline/d; }' -e 's|new URL("../dist/continuity.js", import.meta.url)|"dist/continuity.js"|' tests/continuity.mjs | node --input-type=module
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
```

A separate temporary Host probe approved a blue-tenant billing job, switched releases, branched the job and denied its child. It asserted no red-tenant jobs and no runner frames before review. The runner snapshot yielded these tuples of state, release and visible frame count.

```text
[('completed', 1, 2), ('denied', 2, 0)]
```

## G4 recheck through `06a32b1d`

Pass. No additional findings. Release two now recomputes the expected policy and word count from the synthetic handbook and compares both records before generating a third frame. Terminal evaluation compares every frame in order for the pinned release. This is deterministic fixture verification. Independent approval remains a separate reviewer action.

I exercised all three topics in a temporary release-two Host and verified that runner frames remained hidden before approval. For a fourth job I made the lab word counter return zero. The host held that job and exposed no frames. The probe printed topic, state and runner frame count, followed by aggregate metrics and Observe evaluation scores.

```text
[('delivery', 'completed', 3), ('billing', 'completed', 3), ('access', 'completed', 3), ('billing', 'held', 0)]
{'completed': 3, 'failed': 1, 'passed': 3, 'tokens': 524}
[10000, 10000, 10000, 0]
```

I reran the Python checks above and the Chrome integration with the same PYTHONPATH. The existing pytest-asyncio warning remained. The browser exercise included missing-peer recovery. I reviewed the screenshot dimension assertions in `202e67f4` and left image capture and inspection to G5.

```text
..............................                                           [100%]
30 passed in 0.49s
$ .venv/bin/python apps/maple-web/mesh_lab.py --check
Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts
```
